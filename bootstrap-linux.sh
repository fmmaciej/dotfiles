#!/usr/bin/env bash
# Standalone setup for the local Linux profile. No sudo or application installs.
set -euo pipefail

die() { printf 'bootstrap-linux: %s\n' "$*" >&2; exit 1; }

requirements() {
  local version missing=0
  printf 'Required for setup\n  OK bash %s\n' "$BASH_VERSION"
  if version=$(git --version 2>/dev/null); then
    printf '  OK %s\n' "$version"
  else
    printf '  MISSING git\n'
    missing=1
  fi
  if version=$(stow --version 2>/dev/null) && [[ $version == *'GNU Stow'* ]]; then
    printf '  OK %s\n' "${version%%$'\n'*}"
  else
    printf '  MISSING stow (GNU Stow)\n'
    missing=1
  fi
  if version=$(python3 -IB -c '
import sys, venv, ensurepip
print(sys.version.split()[0])
sys.exit(sys.version_info < (3, 11))
' 2>/dev/null); then
    printf '  OK python3 %s with venv and ensurepip\n' "$version"
  else
    printf '  MISSING python3 3.11+ with venv and ensurepip\n'
    missing=1
  fi
  return "$missing"
}

applications() {
  local app missing=0 library="${XDG_DATA_HOME:-$HOME/.local/share}/dotfiles/flyline/current/libflyline.so"
  printf '\nCLI applications (PATH)\n'
  for app in vim tmux starship atuin yazi fd sk zoxide navi bat eza rg sd; do
    if type -P "$app" >/dev/null; then
      printf '  OK %s\n' "$app"
    else
      printf '  MISSING %s\n' "$app"
      missing=$((missing + 1))
    fi
  done
  printf '\nOptional\n'
  if type -P wezterm >/dev/null; then printf '  OK wezterm\n'; else printf '  - wezterm\n'; fi
  if [[ -f $library && -r $library ]]; then
    printf '  OK flyline (library found; activation not tested)\n'
  else
    printf '  - flyline (x86-64 Linux, Bash 5.3, glibc 2.39+)\n'
  fi
  printf '\nMissing CLI applications: %d (non-blocking).\n' "$missing"
  if (( missing )); then printf 'See docs/installation.md#linux-applications\n'; fi
}

usage='Usage: bash bootstrap-linux.sh [--dry-run | --apply | --check-tools]
Default: preview local Linux setup. Only --apply clones, prepares .venv and links settings.'
if (( $# > 1 )); then printf '%s\n' "$usage" >&2; exit 2; fi
mode=${1---dry-run}
case $mode in
  -h|--help) printf '%s\n' "$usage"; exit 0 ;;
  --dry-run|--apply|--check-tools) ;;
  *) printf '%s\n' "$usage" >&2; exit 2 ;;
esac

[[ ${HOME:-} == /* && -d $HOME ]] || die 'HOME must be an existing absolute directory.'
status=0
requirements || status=1
if [[ $mode == --check-tools || $status != 0 ]]; then
  applications
  exit "$status"
fi

branch=dotfiles-next
url=https://github.com/fmmaciej/dotfiles.git
here=$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo="$HOME/.dotfiles"
if [[ -e $here/.git && -f $here/profiles/linux && -f $here/scripts/dotfiles.sh ]]; then repo=$here; fi
[[ $repo == /* && ! -L $repo ]] || die "Expected an absolute, non-symlink checkout: $repo"
printf '\nLocal Linux profile: %s (%s)\n' "$repo" "$branch"
if [[ ! -e $repo ]]; then
  printf 'Clone %s\n' "$url"
  if [[ $mode == --apply ]]; then
    git clone --branch "$branch" --single-branch -- "$url" "$repo"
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

printf 'Prepare %s and check HOME conflicts with GNU Stow.\n' "$venv"
if [[ $mode == --dry-run ]]; then
  applications
  if [[ -x $python ]] && "$python" -IB -c 'import tomli_w' 2>/dev/null; then
    DOTFILES_PYTHON="$python" bash "$repo/scripts/dotfiles.sh" install --profile linux --dry-run
  else
    printf 'Preview only. --apply checks individual links after checkout and renderer setup, before linking.\n'
  fi
  exit 0
fi

if [[ ! -d $venv ]]; then python3 -IB -m venv "$venv"; fi
"$python" -IB -m pip --isolated --disable-pip-version-check --require-virtualenv install \
  -r "$repo/scripts/dotfiles/core/requirements-render.txt"
DOTFILES_PYTHON="$python" bash "$repo/scripts/dotfiles.sh" install --profile linux --apply
applications
printf 'Linux settings installed. Start a new Bash and run: dot status\n'
