# PowerShell

## Profiles

- PowerShell 7 is required. Windows PowerShell 5.1 profile entry points only
  report that requirement.
- CurrentUserAllHosts loads `.config/powershell/profile.ps1`; CurrentHost does
  not load it again.
- Bootstrap reads each PowerShell edition's `$PROFILE.CurrentUserAllHosts` to
  locate its profile directory; `$HOME\Documents` is not assumed.
- The shared loader runs once per process and sources only numbered modules.
  Starship loads before the zoxide prompt hook.

## Everyday commands

```powershell
dot status
rc
z project
zi project
cheats docker
```

`rc` reloads the aliases, navigation, [cheatsheet picker](navi.md#windows-powershell)
and Git helper. Start a new PowerShell to reload prompt, line editor and
history integrations. `z` uses zoxide; `zi` lists ranked matches in skim.
Cancel to stay in the current directory. `y` changes directory on successful
Yazi selection, and `v` starts Vim.

## Predictions and completion

- PSReadLine uses the [shared palette](../packages.md#shared-terminal-colors)
  for syntax, text selection and inline/list predictions. Start a new
  PowerShell after updating `psreadline.colors.json`.
- Vi mode starts in Insert. `Esc` enters Command mode, `i` returns to Insert.
  `Ctrl+R` is redo in Command mode and history search in Insert mode.
- CompletionPredictor, an experimental module from the PowerShell project, adds
  suggestions from PowerShell's registered tab completers.
- Predictions use `HistoryAndPlugin` with `ListView`; before the module is
  installed, history-only predictions remain available.
- `F2` toggles list/inline suggestions. `Tab` opens the completion menu; Right
  Arrow accepts an inline suggestion at the end of the input line.
- `Ctrl+R` opens [Atuin](atuin.md); `Ctrl+T` remains assigned to skim. Predictions
  also work without either history/file picker.
- Optional: `Install-PSResource CompletionPredictor -Scope CurrentUser`.
  PowerShell 7 supplies PSReadLine. Without the plugin, history predictions remain available.
- Start a new PowerShell after installation/update to load the new module.

[PowerShell predictive IntelliSense](https://learn.microsoft.com/en-us/powershell/scripting/learn/shell/using-predictors)

## Skim

- `Ctrl+R` is a skim history fallback when Atuin is unavailable; Atuin takes over
  the binding after successful initialization.
- `Ctrl+T` inserts a quoted file path selected with skim and a bat preview.
- The file picker starts skim as a direct process, with fd supplied through
  `--cmd`, rather than a native PowerShell pipeline inside the key handler.
  Cancelling leaves the input untouched; closing the picker redraws the prompt.
- Neither uses PSFzf or an `fzf=sk` alias.

## Interactive Nushell

Run `nu` to enter [Nushell](nushell.md), and `exit` to return. PowerShell remains
the WezTerm/psmux default; no profile automatically starts Nu.

## Dotfiles

- `dot <git arguments>` runs Git in the checkout that owns the linked profile.
- `dot check-tools` and `dot guide` show diagnostics and setup tips.
- `dot update` runs `git pull --ff-only`, then that checkout's `bootstrap.ps1 -Apply`
  in PowerShell 7 without loading profiles. It passes the checkout path explicitly,
  so a worktree outside `$HOME\.dotfiles` is also supported.
- If Git fails, bootstrap does not run. Neither command changes the caller's
  directory, resets/stashes local changes or automatically resolves conflicts.

## Proxy

Private configuration stays at `.config/powershell/proxy.local.psd1`, outside
Git. Loading the module defines functions only; proxy is not automatically enabled.

## Starship

Configuration: `.config/starship.toml`.

The existing prompt format is preserved, with the stash symbol escaped correctly.
The previously unused ahead/behind counters remain unused.
