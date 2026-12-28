# shellcheck shell=bash
# Shared by local Bash and Zsh. Portable remote sessions keep Git-only dot.
dot() {
  local repo="$DOTFILES_REPOSITORY" action="${1:-}" selected
  case $action in
    update)
      if [[ $# != 1 ]]; then printf 'Usage: dot update\n' >&2; return 2; fi
      if [[ ! -e $repo/.git || $(command git -C "$repo" symbolic-ref -q --short HEAD) != dotfiles-next ]]; then
        printf 'dot: expected a dotfiles-next checkout.\n' >&2
        return 1
      fi
      selected=$(command bash "$repo/bootstrap.sh" --print-profile) || return
      command git -C "$repo" pull --ff-only || return
      command bash "$repo/bootstrap.sh" --profile "$selected" --apply
      ;;
    check-tools|guide)
      # Diagnostics must work even when Python or the renderer is missing.
      if [[ $# != 1 ]]; then printf 'Usage: dot %s\n' "$action" >&2; return 2; fi
      command bash "$repo/bootstrap.sh" "--$action"
      ;;
    install-flyline|wsl)
      shift
      selected=$(command bash "$repo/bootstrap.sh" --print-profile) || return
      if [[ $action == wsl ]]; then action=integrate-wsl; fi
      command bash "$repo/scripts/dotfiles.sh" "$action" --profile "$selected" "$@"
      ;;
    *) command git -C "$repo" "$@" ;;
  esac
}
