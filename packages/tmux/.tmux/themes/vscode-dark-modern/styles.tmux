# Remote sessions use the package defaults, never a palette from ordinary HOME.
%if "#{==:#{REMOTE_SSH_TMUX_SHELL},}"
if-shell 'test -r "$HOME/.config/dotfiles/colors.tmux"' {
    source-file ~/.config/dotfiles/colors.tmux
    set -gF status-style "fg=#{@fg},bg=#{@bg}"
    setw -gF window-status-style "fg=#{@dimfg},bg=#{@bg}"
    setw -gF window-status-current-style "fg=#{@active_fg},bg=#{@accent},bold"
    set -gF pane-border-style "fg=#{@border}"
    set -gF pane-active-border-style "fg=#{@accent}"
    set -gF message-style "fg=#{@fg},bg=#{@surface}"
    set -gF mode-style "fg=#{@fg},bg=#{@surface}"
    set -gF clock-mode-colour "#{@accent}"
}
%endif
