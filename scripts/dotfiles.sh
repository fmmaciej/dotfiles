#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
case "${1:---help}" in
  -h|--help)
    printf 'Usage: %s COMMAND [OPTIONS]\nCommands: install, uninstall, check-tools, guide, install-flyline, integrate-wsl\nUse COMMAND --help for options. Mutations default to preview.\n' "$0"
    exit 0 ;;
  guide|check-tools)
    if [[ ${2:-} == --help ]]; then printf 'Usage: %s %s --profile linux|wsl|mac\n' "$0" "$1"; exit 0; fi
    if [[ $# != 3 || $2 != --profile || $3 == windows ]]; then
      printf 'Expected --profile linux|wsl|mac; use PowerShell for windows.\n' >&2
      exit 2
    fi
    exec bash "$root/bootstrap.sh" --profile "$3" "--$1" ;;
  install|uninstall|install-flyline|integrate-wsl) ;;
  *) printf 'Unknown command: %s. Use --help.\n' "$1" >&2; exit 2 ;;
esac
command -v nu >/dev/null || { printf 'dotfiles: Nushell 0.118+ required.\n' >&2; exit 1; }
exec nu --no-config-file --no-history "$root/scripts/dotfiles/core/main.nu" "$@"
