# Everyday usage

These are the Bash shortcuts for `linux`, `wsl` and `linux-remote`. Commands that
use optional programs need those programs installed. Start with
[Linux over SSH](linux-remote.md) or [local installation](installation.md#linux).

On [Windows PowerShell](packages/powershell.md#everyday-commands), use the same
`dot status`, `rc`, `v`, `y`, `z`, `zi` and `cheats --print --query docker`
commands. `cheats` always prints on Windows. [psmux](packages/psmux.md) uses
the same prefix, splits, pane navigation and resize keys as tmux.

## Start and reload

```sh
"$HOME/.local/bin/remote-ssh" shell  # after logging in to a prepared host
dot status                          # Git status of the selected dotfiles checkout
rc                                  # reload shell definitions
exit                                # return to the parent shell
```

Locally `rc` sources `~/.bashrc`. Remotely `rc` and `rcrc` reload the runtime
and shared Bash core without reading the account's `.bashrc`. Start a **new**
session after changing selected packages, the editor, prompt or history backend.

## Manage local dotfiles

```bash
dot status
dot update                   # fast-forward and redeploy settings
dot check-tools
dot guide                    # setup tips
dot install-flyline          # preview only
dot install-flyline --apply  # optional Vim-style Bash editor
```

Run these from any directory. `update`, `check-tools` and `guide` work in
local Bash, Zsh and PowerShell. Flyline is for Linux and WSL. Inside WSL,
`dot wsl` previews [Windows integration](wsl.md). Other arguments go to
Git in the owning checkout. In `linux-remote`, `dot` is Git-only.
After pulling new shell definitions, open a fresh shell.

## Navigation and files

| Command | Result |
|---|---|
| `y` or `y ~/src` | Open [Yazi](packages/yazi.md). Quit with `q` to change the shell directory; `Q` leaves it unchanged. |
| `z project` | Jump to a matching directory tracked by zoxide. |
| `zi` or `zi project` | Pick a ranked directory with skim. Cancel to stay put. |
| `v notes.txt` | Open Vim. Use `,s` in Normal mode to reload its configuration. |

## History and line editing

| Key | Action |
|---|---|
| `Ctrl+R` in Insert mode | Search history with [Atuin](packages/atuin.md) when its binding is active. Review the selection before running it. |
| `Esc` then `i` | Switch to Normal mode and back to Insert. |
| `h` / `l`, `x`, `dw` | In Flyline Normal mode, move left/right, delete a character or delete a word. |
| `u` / `Ctrl+R` | In Flyline Normal mode, undo / redo. |

To try it, type `echo FLY_AXC` without pressing Enter, then press
`Esc`, `h`, `x`, `i`, `B`, `Enter`. The result should be `FLY_ABC`.
Readline also supports vi editing. Check the actual editor with the relevant
command:

```bash
printf '%s\n' "$_DOTFILES_LINE_EDITOR"       # local Bash
printf '%s\n' "$REMOTE_SSH_FLYLINE_STATE"    # remote Bash: active when loaded
```

See [Flyline](packages/flyline.md) for installation and recovery.
On the server, `nu` starts [Nushell](packages/nushell.md) when installed.
With Atuin active, both shells share the [selected history](linux-remote.md#history).

## Find a command

```bash
navi --print --query docker
```

Select **List running containers** to print `docker ps` without running it.
`cheats` is an alias for `navi`; use `cheats --print` for the same preview
behavior. See [Navi and skim](packages/navi.md) for adding your own entries.

## Terminal and tmux

On a server, keep using your existing terminal. [WezTerm](packages/wezterm.md)
is optional on local Linux. Run `tmux` to start a session. In remote Bash
the `tmux` alias selects a separate `remote-ssh` socket and the packaged
configuration. Use that same alias to list or attach to those sessions.
The [shared palette](packages.md#shared-terminal-colors) travels with the
remote checkout. After an update, reload tmux with `Ctrl+A`, then `r`.

If colors look different over SSH, check the attached client inside tmux:

```bash
tmux display-message -p '#{client_termfeatures}'
```

Without `RGB`, tmux may approximate the palette with 256 colors. If your
terminal supports truecolor, detach and run `COLORTERM=truecolor tmux attach`
from the remote Bash, or `COLORTERM=truecolor tmux` for a new session.

Press `Ctrl+A`, release it, then use a key below:

| Key | Action |
|---|---|
| `b` / `v` | Split into left/right or top/bottom panes. |
| `h` `j` `k` `l` | Focus the pane to the left, below, above or right. |
| `Ctrl+h` `Ctrl+j` `Ctrl+k` `Ctrl+l` | Resize the pane in that direction. |
| `p` | Toggle synchronized typing across all panes in this window. |
| `[` | Enter copy mode. Select with `v`, move, then copy with `y`. |
| `P` | Paste the tmux buffer. |
| `r` | Reload the current tmux configuration. |
| `d` | Detach. Use `tmux attach` to return. |

## Remote session helpers

| Command | Action |
|---|---|
| `rhelp` | Open `remote-ssh guide`. |
| `ll`, `la` | List files using eza when available, otherwise ls. |
| `..`, `...`, `....` | Go up one, two or three directories. |
| `logrun --output report.log uname -a` | Show and save stdout and stderr. |
| `remote-ssh list --installed` | List managed tools. |
| `remote-ssh update check` | Check upstream without applying changes. |

For an upgrade, follow the [remote migration and update instructions](linux-remote.md#upgrading-an-older-installation).
For local changes, see [where to edit settings](packages.md#where-to-make-a-change)
and [when to reapply Stow](installation.md#updating-local-settings).
