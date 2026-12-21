# shellcheck shell=bash

_dotfiles_navi_dir="${BASH_SOURCE[0]%/*}"

# Prefer skim in remote-ssh sessions; an explicit user selection still wins.
if [[ ${1:-} == --linux-remote && -z ${NAVI_FINDER:-} ]]; then
  if [[ ${NAVI_FINDER+x} ]]; then export _REMOTE_SSH_SAVED_NAVI_FINDER="$NAVI_FINDER"; fi
  export _REMOTE_SSH_OWNED_NAVI_FINDER=skim
fi
: "${NAVI_FINDER:=skim}"
export NAVI_FINDER

if [[ -d "$_dotfiles_navi_dir/cheats" ]]; then
  case ":${NAVI_PATH:-}:" in
    *":$_dotfiles_navi_dir/cheats:"*) ;;
    *)
      if [[ ${1:-} == --linux-remote ]]; then
        export _REMOTE_SSH_NAVI_SEGMENT="$_dotfiles_navi_dir/cheats"
      fi
      if [[ -n "${NAVI_PATH:-}" ]]; then
        export NAVI_PATH="$_dotfiles_navi_dir/cheats:$NAVI_PATH"
      else
        export NAVI_PATH="$_dotfiles_navi_dir/cheats"
      fi
      ;;
  esac
fi

if type -P navi >/dev/null; then
  navi() {
    DOTFILES_NAVI_COLORS="${_dotfiles_skim_colors:-}" "$_dotfiles_navi_dir/bin/navi" "$@"
  }
  alias cheats='navi'
fi
