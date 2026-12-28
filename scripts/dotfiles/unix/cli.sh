#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
case "${1:---help}" in
  install|uninstall|check-tools|guide|install-flyline|integrate-wsl)
    command=$1; shift
    exec bash "$root/commands/$command.sh" "$@" ;;
  --help|-h)
    printf 'Usage: %s COMMAND [OPTIONS]\nCommands: install, uninstall, check-tools, guide, install-flyline, integrate-wsl\nUse COMMAND --help for options. Mutations default to preview.\n' "${DOTFILES_CLI:-$0}" ;;
  *) printf 'Unknown command: %s. Use --help.\n' "$1" >&2; exit 2 ;;
esac
