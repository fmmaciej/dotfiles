# Shared command runtime; never installs dependencies.
dotfiles="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
python="${DOTFILES_PYTHON:-python3}"
if [[ -z ${DOTFILES_PYTHON:-} && -x "$dotfiles/../../.venv/bin/python" ]]; then
  python="$dotfiles/../../.venv/bin/python"
fi
