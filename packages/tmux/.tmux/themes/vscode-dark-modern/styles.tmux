# Local Stow renders the palette. Portable sessions ship the same output.
%if "#{==:#{REMOTE_SSH_TMUX_SHELL},}"
source-file -q ~/.config/dotfiles/colors.tmux
%else
source-file "$DOTFILES_TMUX_HOME/.tmux/remote-colors.tmux"
%endif

# Test after source-file has run, not at config parse time.
if-shell -F "#{@accent}" {
    set -gF status-style "fg=#{@fg},bg=#{@bg}"
    setw -gF window-status-style "fg=#{@dimfg},bg=#{@bg}"
    setw -gF window-status-current-style "fg=#{@active_fg},bg=#{@accent},bold"
    set -gF pane-border-style "fg=#{@border}"
    set -gF pane-active-border-style "fg=#{@accent}"
    set -gF message-style "fg=#{@fg},bg=#{@surface}"
    set -gF mode-style "fg=#{@fg},bg=#{@surface}"
    set -gF clock-mode-colour "#{@accent}"
}
