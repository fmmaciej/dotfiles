return function(config, wezterm)
  local act = wezterm.action
  config.window_frame.font = wezterm.font { family = 'SF Mono', weight = 'Regular' }
  config.window_frame.font_size = 14.0
  config.font = wezterm.font_with_fallback {
    { family = 'SF Mono', weight = 'Regular' },
    { family = 'Symbols Nerd Font', weight = 'Regular' },
  }
  config.default_prog = { '/bin/zsh', '-lc', '~/.config/wezterm/tmux-session.sh' }
  config.keys = {
    { key = 'K', mods = 'CMD', action = act.EmitEvent 'toggle-focus-mode' },
    { key = 'Enter', mods = 'CMD', action = 'ToggleFullScreen' },
    { key = 'n', mods = 'CMD', action = 'SpawnWindow' },
    { key = 'w', mods = 'CMD', action = act.CloseCurrentTab { confirm = true } },
  }
end
