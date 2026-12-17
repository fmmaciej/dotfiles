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
if [[ -d "$dotfiles_dir" ]]; then
  status="$(git --no-optional-locks -C "$dotfiles_dir" status --porcelain --untracked-files=normal)"
  [[ -z "$status" ]] || fail "dotfiles has local changes; cannot set up sparse checkout in $dotfiles_dir."
else
  git clone --filter=blob:none --single-branch --sparse --branch "$dotfiles_branch" -- "$dotfiles_url" "$dotfiles_dir"
fi
if [[ ! -d "$remote_ssh_dir" ]]; then
  git clone --single-branch --branch "$remote_ssh_branch" -- "$remote_ssh_url" "$remote_ssh_dir"
elif [[ ! -f "$remote_ssh_dir/lib/dotfiles-profile.sh" ]]; then
  # An earlier installation may still have the runtime from before sparse support.
  status="$(git --no-optional-locks -C "$remote_ssh_dir" status --porcelain --untracked-files=normal)"
  [[ -z "$status" ]] || fail "remote-ssh has local changes; cannot upgrade $remote_ssh_dir."
  git -C "$remote_ssh_dir" fetch --no-tags origin
  git -C "$remote_ssh_dir" cat-file -e '@{upstream}:lib/dotfiles-profile.sh' 2>/dev/null ||
    fail "The remote-ssh branch $remote_ssh_branch does not support a dotfiles profile."
  git -C "$remote_ssh_dir" merge --ff-only --no-overwrite-ignore '@{upstream}'
fi

# Use the runtime's existing parser for the same key read by shell and update.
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

# shellcheck source=/dev/null
. "$remote_ssh_dir/lib/dotfiles-profile.sh"
scope="$(remote_ssh_dotfiles_profile_paths_at "$dotfiles_dir" HEAD)"
paths=()
while IFS= read -r path; do paths+=("$path"); done <<< "$scope"
remote_ssh_dotfiles_sparse_safe "$dotfiles_dir" "${paths[@]}"
git -C "$dotfiles_dir" sparse-checkout set --cone -- "${paths[@]}"

"$remote_ssh_dir/bin/remote-ssh" install --yes "${tools[@]}"
if (( write_setting )); then
  mkdir -p -- "$config_dir"
  history_setting=''
  if remote_ssh_config_key_allowed REMOTE_SSH_ATUIN_HISTORY &&
    ! remote_ssh_config_file_value_raw REMOTE_SSH_ATUIN_HISTORY >/dev/null; then
    history_setting=$'REMOTE_SSH_ATUIN_HISTORY=isolated\n'
  fi
  printf '\nREMOTE_SSH_DOTFILES_DIR="%s"\n%s' "$dotfiles_dir" "$history_setting" >> "$config"
fi
printf '\nStart: %s shell\n' "${INSTALL_BIN_DIR:-$HOME/.local/bin}/remote-ssh"
