# shellcheck shell=bash
# Sourced by Bash and Zsh. Never run bat or rebuild its binary cache at startup.
_dotfiles_file_colors() {
  local bat_dir="$HOME/.config/bat" eza_dir="$HOME/.config/eza"
  local cache="${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles/bat" theme
  if [[ ${1:-} == --linux-remote ]]; then
    cache="${XDG_CACHE_HOME:-$HOME/.cache}/remote-ssh/bat"
    theme="$(remote_ssh_dotfiles_config_file eza .config/eza/theme.yml)" || theme=''
    eza_dir="${theme%/*}"
    theme="$(remote_ssh_dotfiles_config_file bat .config/bat/themes/Dotfiles.tmTheme)" || theme=''
    bat_dir="${theme%/themes/*}"
  fi

  if [[ -z ${EZA_CONFIG_DIR+x} && -n $eza_dir && -r $eza_dir/theme.yml ]]; then
    export EZA_CONFIG_DIR="$eza_dir"
    if [[ ${1:-} == --linux-remote ]]; then export _REMOTE_SSH_OWNED_EZA_CONFIG_DIR="$eza_dir"; fi
  fi

  theme="$bat_dir/themes/Dotfiles.tmTheme"
  [[ -n $bat_dir && -r $theme ]] || return 0
  [[ -z ${BAT_THEME+x}${BAT_THEME_LIGHT+x}${BAT_THEME_DARK+x}${BAT_CONFIG_PATH+x}${BAT_CONFIG_DIR+x}${BAT_CACHE_PATH+x} ]] || return 0
  [[ ! -f $bat_dir/config ]] || return 0
  export BAT_CONFIG_DIR="$bat_dir" BAT_CACHE_PATH="$cache" BAT_THEME=ansi
  if [[ -f $cache/syntaxes.bin && $cache/themes.bin -nt $theme ]]; then
    export BAT_THEME=Dotfiles
  fi
  if [[ ${1:-} == --linux-remote ]]; then
    export _REMOTE_SSH_OWNED_BAT_CONFIG_DIR="$BAT_CONFIG_DIR"
    export _REMOTE_SSH_OWNED_BAT_CACHE_PATH="$BAT_CACHE_PATH"
    export _REMOTE_SSH_OWNED_BAT_THEME="$BAT_THEME"
  fi
}
_dotfiles_file_colors "${1:-}"
unset -f _dotfiles_file_colors
