# Atuin

## Search colors

The shared config selects `dotfiles` from `themes/dotfiles.toml`.
Change the [shared palette](../packages.md#shared-terminal-colors), then reopen
`Ctrl+R`. An explicit Atuin config or theme directory can take precedence.

With [isolated remote history](../linux-remote.md#history), Atuin 18.24 looks
under `ATUIN_HOME` for themes. When Bash selects Atuin it links the packaged
theme at `$ATUIN_HOME/themes/dotfiles.toml` if absent. Existing files and
links are left alone. If the link cannot be created, history still works.

## Linux and Linux over SSH

Local Linux and WSL use the same Bash integration. Install Atuin 18.18+
with bundled bash-preexec. Bash skips initialization for older or unreadable
versions and keeps its own history if hooks are missing. Check the backend
after starting a fresh shell.

```bash
atuin import bash  # optional, once, to copy existing ~/.bash_history
```

History stays local by default. Deployment neither imports history nor
enables synchronization.

Use `Ctrl+R` in Insert mode to search, then review the selected command
at the prompt. In Flyline Normal mode `Ctrl+R` means redo. `ATUIN_NOBIND`
leaves the Atuin binding disabled. Install Atuin before opening a fresh Bash;
`rc` does not choose a new history backend.

Local Stow renders `~/.config/atuin/config.toml` from the
[shared package](../../packages/atuin/.config/atuin/config.toml).
Remote Bash reads the selected package directly. With Atuin active, `nu`
uses the same history. See [history locations and policies](../linux-remote.md#history).
For effective backend names:

```bash
printf '%s\n' "$_DOTFILES_HISTORY_BACKEND"   # local Bash
printf '%s\n' "$REMOTE_SSH_HISTORY_BACKEND"  # remote Bash
```

## Windows history search

- `Ctrl+R` opens Atuin in PowerShell Insert mode and Nushell. In PowerShell
  Command mode it redoes an edit.
- Selecting a command returns it to the prompt for review; it does not immediately
  execute it (`enter_accept = false`).
- Up Arrow keeps the shell's normal behavior; no AI key bindings are enabled.
- PowerShell keeps skim on `Ctrl+T`, plus PSReadLine/CompletionPredictor suggestions.
- If Atuin is missing or its initialization fails, PowerShell retains skim's
  `Ctrl+R` history fallback.

## Windows data and configuration

- Configuration: `$HOME\.config\atuin\config.toml`, linked with Stow.
- Shell integration sets `ATUIN_CONFIG_DIR` to that directory unless the user has
  already selected another directory.
- New interactive commands are recorded locally with Atuin's standard shell hooks.
  Existing PSReadLine/Nushell history is not deleted or automatically imported.
- Automatic synchronization and Atuin's own update checks are disabled. Bootstrap
  does not register an account, log in, upload history or connect an AI provider.
- History databases and account data stay outside the repository.

To explicitly import old PowerShell history once:

```powershell
atuin import powershell
```

Synchronization, if desired, is a separate user decision; review company policy
before synchronizing work commands.

## Windows setup and updates

Bootstrap/`dot update` installs or updates native Atuin through Scoop. Start a new
PowerShell after updating. Nushell receives the generated integration on its next
launch; see [Nushell](nushell.md).

[Official shell integration](https://docs.atuin.sh/latest/reference/init/)
