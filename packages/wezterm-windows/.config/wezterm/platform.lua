return function(config, wezterm)
  local act = wezterm.action
  if config.colors.tab_bar and config.colors.brights then
    config.set_environment_variables.THEME_SURFACE_BG = config.colors.tab_bar.active_tab.bg_color
    config.set_environment_variables.THEME_ACTIVE_FG = config.colors.brights[8]
  end
  config.window_decorations = 'TITLE|RESIZE'
  config.font = wezterm.font_with_fallback {
    { family = 'SF Mono', weight = 'Regular' },
    { family = 'JetBrains Mono', weight = 'Regular' },
  }
  config.font_size = 11.0
  config.window_frame.font = config.font
  config.window_frame.font_size = 11.0
  config.default_prog = {
    'pwsh.exe', '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
    wezterm.home_dir .. '/.config/wezterm/psmux-session.ps1',
  }
  config.launch_menu = {{
    label = 'PowerShell 7 (without psmux)',
    args = { 'pwsh.exe', '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass',
      '-NoExit', '-Command', ". (Join-Path $HOME '.config/powershell/profile.ps1')" },
  }}
  config.keys = {
    { key = 'Enter', mods = 'ALT', action = act.ToggleFullScreen },
    { key = 'LeftArrow', mods = 'CTRL|SHIFT', action = act.DisableDefaultAssignment },
    { key = 'RightArrow', mods = 'CTRL|SHIFT', action = act.DisableDefaultAssignment },
    { key = 'PageUp', mods = 'SHIFT', action = act.DisableDefaultAssignment },
    { key = 'PageDown', mods = 'SHIFT', action = act.DisableDefaultAssignment },
    { key = 'c', mods = 'CTRL|SHIFT', action = act.CopyTo 'Clipboard' },
    { key = 'v', mods = 'CTRL|SHIFT', action = act.PasteFrom 'Clipboard' },
  }
end
