# remote-ssh-bash-core: 1
# shellcheck shell=bash
# Shared entry. Only the remote runtime supplies this argument; a child Bash
# must not infer the mode from exported variables.
if [[ ${1:-} == --linux-remote ]]; then
  DOTFILES_REPOSITORY="$REMOTE_SSH_DOTFILES_DIR"
  dot() {
    command git -C "$DOTFILES_REPOSITORY" "$@"
  }
else
  [[ $- == *i* ]] || return 0
  _dotfiles_bash_source="$(readlink -f -- "${BASH_SOURCE[0]}")" || return 1
  DOTFILES_REPOSITORY="$(cd -- "$(dirname -- "$_dotfiles_bash_source")/../.." && pwd)" || return 1
  unset _dotfiles_bash_source
  dot() {
    case ${1:-} in
      check-tools|guide|install-flyline)
        local action=$1 profile=linux
        shift
        # Only the WSL profile links this helper from the shared Bash package.
        if [[ $HOME/.local/bin/wsl-open -ef $DOTFILES_REPOSITORY/packages/bash/.local/bin/wsl-open ]]; then
          profile=wsl
        fi
        command bash "$DOTFILES_REPOSITORY/scripts/dotfiles.sh" "$action" --profile "$profile" "$@"
        ;;
      *) command git -C "$DOTFILES_REPOSITORY" "$@" ;;
    esac
  }
  export EDITOR="${EDITOR:-vim}"
  export VISUAL="${VISUAL:-$EDITOR}"
  export PAGER="${PAGER:-less}"
  alias rc='source ~/.bashrc'
  HISTSIZE=200000
  HISTFILESIZE=200000
  HISTCONTROL=ignoreboth
  shopt -s histappend checkwinsize
  set -o vi
  case ":$PATH:" in
    *:"$HOME/.local/bin":*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
  esac
fi

alias v='vim'

# Yazi reports its last directory through a temporary file, never a command.
y() {
  local tmp cwd status
  tmp="$(mktemp "${TMPDIR:-/tmp}/yazi-cwd.XXXXXX")" || return
  command yazi "$@" --cwd-file="$tmp"
  status=$?
  cwd=''
  IFS= read -r cwd < "$tmp" || :
  if [[ $status == 0 && -n "$cwd" && "$cwd" != "$PWD" ]]; then
    builtin cd -- "$cwd" || status=$?
  fi
  command rm -f -- "$tmp"
  return "$status"
}

_dotfiles_history() {
  local selected
  selected="$(builtin history | sed 's/^[[:space:]]*[0-9][0-9]*[[:space:]]*//' |
    awk '{ lines[NR] = $0 } END { for (i = NR; i >= 1; i--) if (!seen[lines[i]]++) print lines[i] }' |
    command sk --prompt='history> ')" || return
  READLINE_LINE="$selected"
  READLINE_POINT=${#READLINE_LINE}
}

if [[ ${1:-} == --linux-remote ]]; then
  _dotfiles_remote_dir="$DOTFILES_REPOSITORY/packages/bash-linux-remote/.config/bash/remote"
  if remote_ssh_dotfiles_has_package bash-linux-remote; then
    # shellcheck source=/dev/null
    source "$_dotfiles_remote_dir/aliases.sh" || return 1
  fi
fi

# Select hooks and history backend once per process; rc does not duplicate them.
_dotfiles_first_load=0
if [[ ${_DOTFILES_TOOLS_INITIALIZED:-0} != 1 || ${_DOTFILES_TOOLS_PID:-} != "${BASHPID:-$$}" ]]; then
  _dotfiles_first_load=1
  _DOTFILES_TOOLS_PID=${BASHPID:-$$}
  _DOTFILES_LINE_EDITOR=readline
  _DOTFILES_HISTORY_BACKEND=bash
  export -n _DOTFILES_TOOLS_INITIALIZED _DOTFILES_TOOLS_PID _DOTFILES_LINE_EDITOR _DOTFILES_HISTORY_BACKEND

fi

if [[ ${1:-} == --linux-remote ]]; then
  if (( _dotfiles_first_load )); then
    # A nested session makes a fresh selection. Undo only values still owned
    # by its parent; an intervening user edit takes precedence over the backup.
    for _key in YAZI_CONFIG_HOME ATUIN_CONFIG_DIR STARSHIP_CONFIG SKIM_OPTIONS_FILE NAVI_FINDER \
                EZA_CONFIG_DIR BAT_CONFIG_DIR BAT_CACHE_PATH BAT_THEME; do
      _owned="_REMOTE_SSH_OWNED_$_key"
      _saved="_REMOTE_SSH_SAVED_$_key"
      if [[ -n ${!_owned-} && ${!_key-} == "${!_owned-}" ]]; then
        if [[ ${!_saved+x} ]]; then
          export "$_key=${!_saved}"
        else
          unset "$_key"
        fi
      fi
      unset "$_owned" "$_saved"
    done
    unset _key _owned _saved
    if [[ -n ${_REMOTE_SSH_NAVI_SEGMENT:-} && -n ${NAVI_PATH:-} ]]; then
      _paths=":$NAVI_PATH:"
      _paths="${_paths/":$_REMOTE_SSH_NAVI_SEGMENT:"/:}"
      if [[ $_paths == : ]]; then
        unset NAVI_PATH
      else
        _paths="${_paths#:}"
        export NAVI_PATH="${_paths%:}"
      fi
      unset _paths
    fi
    unset _REMOTE_SSH_NAVI_SEGMENT
    if _file_colors="$(remote_ssh_dotfiles_config_file common .config/dotfiles/file-colors.sh)"; then
      # shellcheck source=/dev/null
      source "$_file_colors" --linux-remote
    fi
    unset _file_colors
    source "$DOTFILES_REPOSITORY/packages/bash/.config/bash/zoxide.bash" || return 1
    if remote_ssh_dotfiles_has_package bash-linux-remote; then
      # Preexec must precede Starship; Atuin finalizes history ownership.
      for _dotfiles_hook in "$_dotfiles_remote_dir"/[0-9]*.sh; do
        # shellcheck source=/dev/null
        source "$_dotfiles_hook" || return 1
      done
      unset _dotfiles_hook
    fi
    if remote_ssh_dotfiles_has_package navi; then
      source "$DOTFILES_REPOSITORY/packages/navi/.config/navi/init.bash" --linux-remote || return 1
    fi
    _DOTFILES_TOOLS_INITIALIZED=1
  fi
  unset _dotfiles_first_load
  _REMOTE_SSH_BASH_READY=1
  return 0
fi

if (( _dotfiles_first_load )); then
  _DOTFILES_TOOLS_INITIALIZED=1
  if [[ -r "$HOME/.config/dotfiles/file-colors.sh" ]]; then
    # shellcheck source=/dev/null
    source "$HOME/.config/dotfiles/file-colors.sh" --local
  fi
  _dotfiles_skim_colors="$HOME/.config/skim/dotfiles.colors"
  if [[ -z ${SKIM_OPTIONS_FILE+x} && -r $_dotfiles_skim_colors ]]; then
    export SKIM_OPTIONS_FILE="$_dotfiles_skim_colors"
  fi
  if [[ -r "$HOME/.config/navi/init.bash" ]]; then
    # shellcheck source=/dev/null
    source "$HOME/.config/navi/init.bash"
  fi

  if [[ -r /usr/share/bash-completion/bash_completion ]]; then
    # shellcheck source=/dev/null
    source /usr/share/bash-completion/bash_completion
  elif [[ -r /etc/bash_completion ]]; then
    # shellcheck source=/dev/null
    source /etc/bash_completion
  fi
  complete -o filenames -d z

  export SKIM_DEFAULT_OPTIONS="${SKIM_DEFAULT_OPTIONS:---height=40% --reverse --border}"
  if command -v fd >/dev/null 2>&1; then
    export SKIM_DEFAULT_COMMAND="${SKIM_DEFAULT_COMMAND:-fd --type f --hidden --exclude .git}"
  fi
  if command -v sk >/dev/null 2>&1; then
    bind -m emacs -x '"\C-r":_dotfiles_history'
    bind -m vi-insert -x '"\C-r":_dotfiles_history'
  fi

  # Atuin >= 18.18 includes bash-preexec. Keep Bash history if hooks are absent.
  # Keep vi command-mode Ctrl-R for redo and ordinary Up/k history navigation.
  if command -v atuin >/dev/null 2>&1; then
    if ! _dotfiles_atuin_version=$(command atuin --version 2>/dev/null) ||
       [[ ! $_dotfiles_atuin_version =~ ^atuin[[:space:]]+([0-9]+)\.([0-9]+)\.([0-9]+) ]] ||
       (( BASH_REMATCH[1] < 18 || (BASH_REMATCH[1] == 18 && BASH_REMATCH[2] < 18) )); then
      printf 'dotfiles: Atuin >= 18.18 required; keeping Bash history.\n' >&2
    elif _dotfiles_init="$(command atuin init bash --disable-up-arrow --disable-ctrl-r --disable-ai)" &&
      [[ -n "$_dotfiles_init" ]] && eval "$_dotfiles_init" &&
      [[ ${__atuin_initialized:-} == true && -n ${bash_preexec_imported:-} ]] &&
      declare -F atuin-bind >/dev/null; then
      if [[ -z ${ATUIN_NOBIND:-} ]]; then
        atuin-bind -m emacs '\C-r' atuin-search-emacs
        atuin-bind -m vi-insert '\C-r' atuin-search-viins
      fi
      _DOTFILES_HISTORY_BACKEND=atuin
      HISTFILE=
    else
      printf 'dotfiles: Atuin initialization failed or preexec hooks are unavailable; keeping Bash history.\n' >&2
    fi
    unset _dotfiles_atuin_version
  fi

  source "$DOTFILES_REPOSITORY/packages/bash/.config/bash/zoxide.bash" || return 1
  # Load the prompt last so it can share Atuin's preexec backend.
  if command -v starship >/dev/null 2>&1; then
    if _dotfiles_init="$(command starship init bash)"; then
      eval "$_dotfiles_init"
    fi
  fi
  unset _dotfiles_init

  if [[ -r ${XDG_CONFIG_HOME:-$HOME/.config}/bash/flyline.bash ]]; then
    # shellcheck source=/dev/null
    source "${XDG_CONFIG_HOME:-$HOME/.config}/bash/flyline.bash"
    _dotfiles_flyline_initialize
    export -n _DOTFILES_FLYLINE_STATE
  fi
fi
unset _dotfiles_first_load
return 0
