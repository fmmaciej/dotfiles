# shellcheck shell=bash

ensure_this_file_sourced

if have nu && [[ -n "${REMOTE_SSH_DOTFILES_PACKAGES:-}" ]] &&
  remote_ssh_dotfiles_config_file nushell config.nu >/dev/null; then
  nu() (
    local config state autoload
    config="$(remote_ssh_dotfiles_config_file nushell config.nu)" || return 1
    state="${XDG_STATE_HOME:-$HOME/.local/state}/remote-ssh/nushell"
    mkdir -p -- "$state" || return 1
    if [[ "${REMOTE_SSH_HISTORY_BACKEND:-}" == atuin ]]; then
      autoload="$(mktemp -d "$state/autoload.XXXXXX")" || return 1
      # shellcheck disable=SC2064 # The trap runs after the function locals unwind.
      trap "$(printf 'rm -f -- %q; rmdir -- %q' "$autoload/atuin.nu" "$autoload")" EXIT
      if command atuin init nu --disable-up-arrow --disable-ai > "$autoload/atuin.nu"; then
        NU_VENDOR_AUTOLOAD_DIR="$autoload" \
          command nu --config-home "$state" --config "$config" "$@"
        return $?
      fi
      printf 'remote-ssh: Atuin initialization for Nushell failed; using Nushell history.\n' >&2
    fi
    command nu --config-home "$state" --config "$config" "$@"
  )
  alias nushell=nu
fi
