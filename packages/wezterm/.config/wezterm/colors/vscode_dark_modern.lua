-- WezTerm adapter for the shared dotfiles colors.
local wezterm = require 'wezterm'
local shared = dofile(wezterm.home_dir .. '/.config/dotfiles/colors.lua')
local M = {}

M.colors = {
  foreground = shared.foreground,
  background = shared.background,
  cursor_bg = shared.cursor,
  cursor_border = shared.cursor,
  cursor_fg = shared.background,
  selection_bg = shared.selection_background,
  selection_fg = shared.selection_foreground,
  ansi = shared.ansi,
  brights = shared.brights,
  tab_bar = {
    background = shared.background,
    active_tab = { bg_color=shared.surface, fg_color=shared.foreground },
    inactive_tab = { bg_color=shared.background, fg_color=shared.dim_foreground },
    inactive_tab_hover = { bg_color=shared.hover_surface, fg_color=shared.foreground },
    new_tab = { bg_color=shared.background, fg_color=shared.dim_foreground },
    new_tab_hover = { bg_color=shared.hover_surface, fg_color=shared.foreground },
  },
}

-- Keep the environment contract for other terminal tools.
function M.env()
  return {
    THEME_BG      = M.colors.background,
    THEME_FG      = M.colors.foreground,
    THEME_CURSOR  = M.colors.cursor_bg,
    THEME_ACCENT  = shared.accent,
    THEME_SEL_BG  = M.colors.selection_bg,
    THEME_SEL_FG  = M.colors.selection_fg,
    THEME_DIM_FG  = shared.dim_foreground,
    THEME_BORDER  = shared.border,
  }
end

return M
