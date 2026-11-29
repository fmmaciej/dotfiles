#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib/runtime.sh"
exec "$python" -B "$dotfiles/core/deploy.py" install-flyline "$@"
