#!/usr/bin/env bash
set -euo pipefail

dotfiles_url="${DOTFILES_REPO_URL:-https://github.com/fmmaciej/dotfiles.git}"
dotfiles_branch="${DOTFILES_BRANCH:-dotfiles-next}"
remote_ssh_url="${REMOTE_SSH_REPO_URL:-https://github.com/fmmaciej/remote-ssh.git}"
remote_ssh_branch="${REMOTE_SSH_BRANCH:-dotfiles-next}"
tools=(starship fd sd sk rg eza zoxide bat)

usage() {
  printf 'Usage: bash bootstrap-linux-remote.sh [--apply]\n'
}

fail() {
  printf 'linux-remote bootstrap: %s\n' "$*" >&2
  exit 1
}

case "$#:${1-}" in
  0:) apply=0 ;;
  1:--apply) apply=1 ;;
  1:-h|1:--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

[[ "${HOME:-}" == /* && -d "$HOME" ]] || fail 'HOME must be an existing absolute directory.'
share="$HOME/.local/share"
dotfiles_dir="$share/dotfiles"
remote_ssh_dir="$share/remote-ssh"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/remote-ssh"
config="$config_dir/config"

[[ "$dotfiles_dir" != *$'\n'* && "$dotfiles_dir" != *$'\r'* ]] ||
  fail 'The dotfiles path must fit on one line.'
command -v git >/dev/null 2>&1 || fail 'Git is required.'

check_checkout() {
  local dir="$1" url="$2" branch="$3"
  git check-ref-format --branch "$branch" >/dev/null || fail "Invalid branch: $branch"
  if [[ ! -e "$dir" && ! -L "$dir" ]]; then
    printf 'Clone %s (%s) into %s\n' "$url" "$branch" "$dir"
    return
  fi
  if [[ -L "$dir" || ! -d "$dir/.git" || -L "$dir/.git" ]] ||
     [[ "$(git -C "$dir" config --get remote.origin.url)" != "$url" ||
        "$(git -C "$dir" symbolic-ref --quiet HEAD)" != "refs/heads/$branch" ||
        "$(git -C "$dir" rev-parse --symbolic-full-name '@{upstream}')" != "refs/remotes/origin/$branch" ]]; then
    fail "Conflicting checkout at $dir (expected $url, branch $branch tracking origin/$branch)."
  fi
  printf 'Use existing checkout: %s\n' "$dir"
}

check_checkout "$dotfiles_dir" "$dotfiles_url" "$dotfiles_branch"
check_checkout "$remote_ssh_dir" "$remote_ssh_url" "$remote_ssh_branch"
if [[ -L "$config" || ( -e "$config" && ( ! -f "$config" || ! -r "$config" ) ) ]]; then
  fail "Expected a readable ordinary configuration file at $config."
fi
printf 'Check out only the packages selected by profiles/linux-remote\n'
printf 'Install %s with remote-ssh and configure %s\n' "${tools[*]}" "$config"
if (( ! apply )); then
  printf 'Preview only. Use --apply to install.\n'
  exit 0
fi

mkdir -p -- "$share"
pending="${XDG_STATE_HOME:-$HOME/.local/state}/remote-ssh/dotfiles-bootstrap.pending"
printf -v identity 'v1\n%s\n%s\n%s' "$remote_ssh_dir" "$dotfiles_dir" "$config"
new_install=0
if [[ -e "$pending" || -L "$pending" ]]; then
  [[ -f "$pending" && ! -L "$pending" && "$(cat -- "$pending")" == "$identity" ]] ||
    fail "Conflicting bootstrap state: $pending"
  new_install=1
fi
if [[ -d "$dotfiles_dir" ]]; then
  status="$(git --no-optional-locks -C "$dotfiles_dir" status --porcelain --untracked-files=normal)"
  [[ -z "$status" ]] || fail "dotfiles has local changes; cannot set up sparse checkout in $dotfiles_dir."
  git -C "$dotfiles_dir" fetch --no-tags origin
else
  git clone --filter=blob:none --single-branch --sparse --branch "$dotfiles_branch" -- "$dotfiles_url" "$dotfiles_dir"
fi
target="$(git -C "$dotfiles_dir" rev-parse --verify '@{upstream}^{commit}')"
git -C "$dotfiles_dir" merge-base --is-ancestor HEAD "$target" ||
  fail 'dotfiles cannot be fast-forwarded.'

runtime_target=''
if [[ ! -d "$remote_ssh_dir" ]]; then
  # A failed installer leaves a checkout behind. Remember the initial policy
  # before cloning, without treating older, unmarked installations as new.
  if (( ! new_install )); then
    mkdir -p -- "${pending%/*}"
    (umask 077; set -C; printf '%s\n' "$identity" > "$pending")
    new_install=1
  fi
  git clone --single-branch --branch "$remote_ssh_branch" -- "$remote_ssh_url" "$remote_ssh_dir"
elif ! grep -q '^remote_ssh_dotfiles_core_v1()' "$remote_ssh_dir/lib/dotfiles-profile.sh" 2>/dev/null; then
  # Never use the legacy update preflight for the first migration.
  status="$(git --no-optional-locks -C "$remote_ssh_dir" status --porcelain --untracked-files=normal)"
  [[ -z "$status" ]] || fail "remote-ssh has local changes; cannot upgrade $remote_ssh_dir."
  git -C "$remote_ssh_dir" fetch --no-tags origin
  runtime_target="$(git -C "$remote_ssh_dir" rev-parse --verify '@{upstream}^{commit}')"
  git -C "$remote_ssh_dir" merge-base --is-ancestor HEAD "$runtime_target" ||
    fail 'remote-ssh cannot be fast-forwarded.'
fi

# Validate the fetched pair, not the old profile or the old parser. No code
# from the dotfiles tree runs during this check.
parser="$(git -C "$remote_ssh_dir" cat-file blob "${runtime_target:-HEAD}:lib/dotfiles-profile.sh")"
# shellcheck source=/dev/null
source /dev/stdin <<< "$parser"
if ! declare -F remote_ssh_dotfiles_core_v1 >/dev/null ||
   ! declare -F remote_ssh_dotfiles_read_checkout >/dev/null; then
  fail "The remote-ssh branch $remote_ssh_branch does not support the required Bash core."
fi
scope="$(remote_ssh_dotfiles_profile_paths_at "$dotfiles_dir" "$target")"
paths=()
while IFS= read -r path; do paths+=("$path"); done <<< "$scope"
remote_ssh_dotfiles_sparse_safe "$dotfiles_dir" "${paths[@]}"
remote_ssh_dotfiles_ignored_safe "$dotfiles_dir" "$target"

# Check the installed runtime's configuration before advancing either HEAD.
# A different configured checkout may still need the old runtime.
# shellcheck source=/dev/null
. "$remote_ssh_dir/shell/config.lib.sh"
if ! remote_ssh_config_key_allowed REMOTE_SSH_DOTFILES_DIR ||
   [[ ! -r "$remote_ssh_dir/lib/dotfiles-profile.sh" ]]; then
  fail "The remote-ssh branch $remote_ssh_branch does not support a dotfiles checkout."
fi
write_setting=1
if configured="$(remote_ssh_config_file_value_raw REMOTE_SSH_DOTFILES_DIR)"; then
  [[ "$configured" == "$dotfiles_dir" ]] || fail "REMOTE_SSH_DOTFILES_DIR already points to $configured in $config."
  write_setting=0
fi

if [[ -n "$runtime_target" ]]; then
  git -C "$remote_ssh_dir" merge --ff-only --no-overwrite-ignore "$runtime_target"
fi
git -C "$dotfiles_dir" merge --ff-only --no-overwrite-ignore "$target"
git -C "$dotfiles_dir" sparse-checkout set --cone -- "${paths[@]}"

"$remote_ssh_dir/bin/remote-ssh" install --yes "${tools[@]}"
if (( write_setting )); then
  mkdir -p -- "$config_dir"
  history_setting=''
  if (( new_install )) && remote_ssh_config_key_allowed REMOTE_SSH_ATUIN_HISTORY &&
    ! remote_ssh_config_file_value_raw REMOTE_SSH_ATUIN_HISTORY >/dev/null; then
    history_setting=$'REMOTE_SSH_ATUIN_HISTORY=isolated\n'
  fi
  printf '\nREMOTE_SSH_DOTFILES_DIR="%s"\n%s' "$dotfiles_dir" "$history_setting" >> "$config"
fi
if (( new_install )); then rm -- "$pending"; fi
printf '\nStart: %s shell\n' "${INSTALL_BIN_DIR:-$HOME/.local/bin}/remote-ssh"
