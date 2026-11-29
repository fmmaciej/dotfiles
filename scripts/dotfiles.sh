#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export DOTFILES_CLI="$0"
exec bash "$root/dotfiles/unix/cli.sh" "$@"
