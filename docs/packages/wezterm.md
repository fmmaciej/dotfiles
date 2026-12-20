# WezTerm

## Linux

The local `linux` profile links the [shared configuration](../../packages/wezterm/.wezterm.lua)
and renders `colors.lua`. Install WezTerm separately if you use it.
The SSH profile does not install a terminal or change your client's settings;
WSL can optionally run in WezTerm on Windows. On Fedora 45, only the Lua
palette was verified; the graphical application was unavailable.

## Windows startup

WezTerm runs `.config/wezterm/psmux-session.ps1`:

- With no sessions, creates `main`.
- Otherwise, skim offers existing sessions and `[NEW]`.
- Cancelling creates or attaches `main`, without creating a duplicate.
- The launch menu also offers plain PowerShell 7 without psmux.

See [psmux](psmux.md) for sessions, panes and copy-mode keys.

## Windows appearance

- VS Code Dark Modern.
- System-installed SF Mono 11; bundled JetBrains Mono fallback.
- Line height 1.05, WebGPU, 120 FPS, hidden tabs, 100000-line scrollback.
- No font binaries are included or downloaded by bootstrap.

## Windows keys

| Keys | Action |
| --- | --- |
| `Ctrl+Shift+C/V` | Clipboard copy/paste |
| `Alt+Enter` | Fullscreen |

Ctrl+A and the pane/window bindings belong to psmux. Shift+PageUp/PageDown are
passed through for psmux copy mode instead of scrolling the outer terminal.

## Shared colors

WezTerm, GNU tmux and psmux share [colors from the `common` package](../packages.md#shared-terminal-colors).
WezTerm reads the generated `colors.lua` and still exports `THEME_*` for other
terminal tools. The two multiplexers no longer use those environment variables;
they read their own generated files directly.

After installing the updated color files, reload WezTerm and the multiplexer
configuration to pick up the changes: press `Ctrl+A`, then `r`, in tmux or psmux.
You do not need to kill existing sessions.

[WezTerm fonts](https://wezterm.org/config/fonts.html)
