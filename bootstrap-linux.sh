#!/usr/bin/env bash
# Compatibility for existing checkouts. New standalone downloads use bootstrap.sh.
set -eu
script="$(dirname -- "$0")/bootstrap.sh"
if [[ ! -f $script ]]; then
  printf 'Download https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.sh instead.\n' >&2
  exit 1
fi
exec bash "$script" --profile linux "$@"
