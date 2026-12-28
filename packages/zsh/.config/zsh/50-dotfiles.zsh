# Resolve this module's source, including Stow links and linked worktrees.
typeset -g DOTFILES_REPOSITORY="${${(%):-%x}:A:h:h:h:h:h}"

unalias dot 2>/dev/null

source "$DOTFILES_REPOSITORY/scripts/dotfiles/unix/lib/dot.sh" || return 1
