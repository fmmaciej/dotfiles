# shellcheck shell=bash

ensure_this_file_sourced

case $- in
  *i*) ;;
  *) return 0 ;;
esac

__remote_starship_config="$(remote_ssh_dotfiles_config_file starship .config/starship.toml)" || return 0
if [[ ${STARSHIP_CONFIG+x} ]]; then export _REMOTE_SSH_SAVED_STARSHIP_CONFIG="$STARSHIP_CONFIG"; fi
export STARSHIP_CONFIG="$__remote_starship_config"
export _REMOTE_SSH_OWNED_STARSHIP_CONFIG="$STARSHIP_CONFIG"
unset __remote_starship_config
have starship || return 0

case "${BASH_VERSION:+bash}${ZSH_VERSION:+zsh}" in
  bash)
    eval "$(starship init bash)" || return 0
    ;;
  zsh)
    eval "$(starship init zsh)"
    ;;
esac
