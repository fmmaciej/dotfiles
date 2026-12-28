#!/usr/bin/env bash
# Standalone setup for the local Linux profile. No sudo or application installs.
set -euo pipefail

die() { printf 'bootstrap-linux: %s\n' "$*" >&2; exit 1; }
row() { printf '  %-9s %s\n' "[$1]" "$2"; }

requirements() {
  local version missing=0
  printf '\nRequired:\n'
  row OK "bash        ${BASH_VERSION%%(*}"
  if version=$(git --version 2>/dev/null); then
    row OK "git         ${version#git version }"
  else
    row MISSING git
    missing=1
  fi
  if version=$(stow --version 2>/dev/null) && [[ $version == *'GNU Stow'* ]]; then
    version=${version%%$'\n'*}
    row OK "stow        ${version##* }"
  else
    row MISSING 'stow (GNU Stow)'
    missing=1
  fi
  if version=$(python3 -IB -c '
import sys, venv, ensurepip
print(sys.version.split()[0])
sys.exit(sys.version_info < (3, 11))
' 2>/dev/null); then
    row OK "python3     $version (venv, ensurepip)"
  else
    row MISSING 'python3 3.11+ with venv and ensurepip'
    missing=1
  fi
  return "$missing"
}

available() { type -P "$1" >/dev/null; }

check_atuin() {
  local version
  atuin_state=missing
  if ! available atuin; then
    row MISSING atuin
  elif version=$(command atuin --version 2>/dev/null) &&
       [[ $version =~ ^atuin[[:space:]]+([0-9]+)\.([0-9]+)\.([0-9]+) ]]; then
    version=${BASH_REMATCH[1]}.${BASH_REMATCH[2]}.${BASH_REMATCH[3]}
    if (( BASH_REMATCH[1] > 18 || (BASH_REMATCH[1] == 18 && BASH_REMATCH[2] >= 18) )); then
      atuin_state=ready
      row OK "atuin       $version"
    else
      atuin_state=old
      row WARN "atuin       $version, requires >= 18.18"
    fi
  else
    atuin_state=unknown
    row WARN 'atuin       unknown version'
  fi
}

check_flyline() {
  local library="${XDG_DATA_HOME:-$HOME/.local/share}/dotfiles/flyline/current/libflyline.so" libc
  offer_flyline=0
  if [[ $(uname -s 2>/dev/null) != Linux || $(uname -m 2>/dev/null) != x86_64 ]]; then
    row WARN 'flyline     requires x86_64 Linux'
  elif [[ ${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]} != 5.3 ]]; then
    row WARN 'flyline     requires Bash 5.3'
  elif ! libc=$(getconf GNU_LIBC_VERSION 2>/dev/null) ||
       [[ ! $libc =~ ^glibc\ ([0-9]+)\.([0-9]+) ]] ||
       (( BASH_REMATCH[1] < 2 || (BASH_REMATCH[1] == 2 && BASH_REMATCH[2] < 39) )); then
    row WARN 'flyline     requires glibc >= 2.39'
  elif [[ -f $library && -r $library ]]; then
    row OK 'flyline     library found; activation not tested'
  else
    row MISSING 'flyline     compatible'
    offer_flyline=1
  fi
}

applications() {
  local app
  printf '\nApplications:\n'
  for app in vim tmux starship atuin yazi fd sk zoxide navi bat eza rg sd; do
    if [[ $app == atuin ]]; then
      check_atuin
    elif available "$app"; then
      row OK "$app"
    elif [[ $app == sk ]]; then
      row MISSING 'sk (skim)'
    else
      row MISSING "$app"
    fi
  done
  printf '\nOptional:\n'
  if available wezterm; then row OK wezterm; else row MISSING wezterm; fi
  check_flyline
}

next_steps() {
  local cache="${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles/bat"
  local theme="$HOME/.config/bat/themes/Dotfiles.tmTheme"
  printf '\nNext steps:\n  Restart shell:  exec bash -l\n'
  case $atuin_state in
    ready)
      printf '  Atuin:          Ctrl+R (local history, sync off by default)\n'
      if [[ -f $HOME/.bash_history && -s $HOME/.bash_history ]]; then
        printf '  Import once:    atuin import bash (optional)\n'
      fi ;;
    old) printf '  Atuin:          upgrade to >= 18.18 (using Bash history)\n' ;;
    unknown) printf '  Atuin:          check atuin --version (requires >= 18.18)\n' ;;
  esac
  if available vim && [[ ! -d $HOME/.vim/plugged ]]; then
    printf '  Vim plugins:    vim +PlugInstall +qall\n'
  fi
  if available bat && [[ ! -f $cache/syntaxes.bin || ! $cache/themes.bin -nt $theme ]]; then
    printf '  Bat theme:      bat cache --build (then restart Bash)\n'
  fi
  if (( offer_flyline )); then
    printf '  Flyline (Vim):  %q install-flyline --profile linux --apply\n' "$cli"
  fi
  if [[ $mode == --guide ]]; then
    if available yazi; then printf '  Yazi:           y (follow directory on exit)\n'; fi
    if available zoxide; then
      if available sk; then printf '  zoxide:         z, zi\n'; else printf '  zoxide:         z\n'; fi
    fi
    if available tmux; then printf '  tmux prefix:    Ctrl+A\n'; fi
    if available navi && available sk; then printf '  Navi:           navi --print\n'; fi
    printf '  Flyline:        fmmaciej/flyline (optional; Readline fallback)\n'
  else
    printf '  Guide:          %q guide --profile linux\n' "$cli"
  fi
  printf '\nDocumentation: docs/installation.md, docs/usage.md, docs/packages.md\n'
}

usage='Usage: bash bootstrap-linux.sh [--dry-run | --apply | --check-tools | --guide]
Default: preview local Linux setup. Only --apply clones, prepares .venv and links settings.'
if (( $# > 1 )); then printf '%s\n' "$usage" >&2; exit 2; fi
mode=${1---dry-run}
case $mode in
  -h|--help) printf '%s\n' "$usage"; exit 0 ;;
  --dry-run|--apply|--check-tools|--guide) ;;
  *) printf '%s\n' "$usage" >&2; exit 2 ;;
esac

[[ ${HOME:-} == /* && -d $HOME ]] || die 'HOME must be an existing absolute directory.'
branch=dotfiles-next
url=https://github.com/fmmaciej/dotfiles.git
here=${BASH_SOURCE[0]%/*}
if [[ $here == "${BASH_SOURCE[0]}" ]]; then here=.; fi
here=$(cd -P -- "$here" && pwd)
repo="$HOME/.dotfiles"
if [[ -e $here/.git && -f $here/profiles/linux && -f $here/scripts/dotfiles.sh ]]; then repo=$here; fi
cli="$repo/scripts/dotfiles.sh"
if [[ $repo == "$PWD" ]]; then cli=./scripts/dotfiles.sh; fi
printf 'Dotfiles - Linux\nProfile: linux\nRepository: %s\n' "$repo"
if [[ $mode == --guide ]]; then
  printf '\nCompatibility:\n'
  check_atuin
  check_flyline
  next_steps
  exit 0
fi
status=0
requirements || status=1
applications
if [[ $mode == --check-tools || $status != 0 ]]; then exit "$status"; fi

[[ $repo == /* && ! -L $repo ]] || die "Expected an absolute, non-symlink checkout: $repo"
printf '\nDeployment:\n'
if [[ ! -e $repo ]]; then
  if [[ $mode == --apply ]]; then
    git clone --quiet --branch "$branch" --single-branch -- "$url" "$repo"
  else
    printf '  Clone %s (%s)\n' "$url" "$branch"
  fi
fi

venv="$repo/.venv"
python="$venv/bin/python"
if [[ -e $repo ]]; then
  [[ -e $repo/.git && -f $repo/profiles/linux && -f $repo/scripts/dotfiles.sh &&
     $(git -C "$repo" symbolic-ref --short -q HEAD) == "$branch" ]] ||
    die "Expected a $branch dotfiles checkout at $repo. No checkout was switched or replaced."
  if [[ -e $venv || -L $venv ]]; then
    [[ ! -L $venv && -f $venv/pyvenv.cfg && -x $python ]] ||
      die "Invalid or redirected environment: $venv"
    "$python" -IB -c '
import sys, pathlib
sys.exit(sys.version_info < (3, 11) or sys.prefix == sys.base_prefix
         or not pathlib.Path(sys.prefix).samefile(sys.argv[1]))
' "$venv" ||
      die "Expected a working Python 3.11+ virtual environment at $venv"
  fi
fi

if [[ -f $HOME/.bash_history ]]; then printf '  ~/.bash_history is preserved.\n'; fi
if [[ $mode == --dry-run ]]; then
  if [[ -x $python ]] && "$python" -IB -c 'import tomli_w' 2>/dev/null; then
    DOTFILES_PYTHON="$python" bash "$cli" install --profile linux --dry-run --summary
  else
    printf '  Preview only. --apply prepares .venv and checks conflicts before linking.\n'
  fi
  exit 0
fi

row OK Repository
if [[ ! -d $venv ]]; then python3 -IB -m venv "$venv"; fi
"$python" -IB -m pip --isolated --disable-pip-version-check --require-virtualenv install --quiet \
  -r "$repo/scripts/dotfiles/core/requirements-render.txt"
row OK 'Python environment'
DOTFILES_PYTHON="$python" bash "$cli" install --profile linux --apply --summary
next_steps
printf '\nDone.\n'
