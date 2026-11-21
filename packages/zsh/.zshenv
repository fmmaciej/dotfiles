# Shared environment; platform-specific paths remain in the overlay.
export EDITOR="vim"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"
[[ ! -r "$HOME/.config/zsh/platform-env.zsh" ]] || source "$HOME/.config/zsh/platform-env.zsh"
