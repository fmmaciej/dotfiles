# shellcheck shell=bash

ensure_this_file_sourced

if have yazi; then
  if [[ -n "${REMOTE_SSH_DOTFILES_PACKAGES:-}" ]] &&
    __remote_yazi_config="$(remote_ssh_dotfiles_config_file yazi .config/yazi/yazi.toml)"; then
    if [[ ${YAZI_CONFIG_HOME+x} ]]; then export _REMOTE_SSH_SAVED_YAZI_CONFIG_HOME="$YAZI_CONFIG_HOME"; fi
    export YAZI_CONFIG_HOME="${__remote_yazi_config%/*}"
    export _REMOTE_SSH_OWNED_YAZI_CONFIG_HOME="$YAZI_CONFIG_HOME"
    unset __remote_yazi_config
  fi
fi
