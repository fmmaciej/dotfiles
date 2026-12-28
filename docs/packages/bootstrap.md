# Bootstrap

## Windows quick start

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.ps1 -OutFile bootstrap.ps1
.\bootstrap.ps1 -CheckTools
.\bootstrap.ps1
.\bootstrap.ps1 -Apply
```

In an existing checkout, skip the download. Use non-admin PowerShell 7
on Windows x64 with native symlink permission. Install Git, PowerShell 7
and MSYS2 yourself. Windows PowerShell (`powershell.exe`) locates its own
profile. For example, if you use Scoop:

```powershell
scoop install git pwsh msys2
```

In the MSYS2 shell, update normally and install the deployment tools:

```sh
pacman -Syu
pacman -S --needed stow python python-pip
```

If MSYS2 requests a restart, reopen it and complete the update first.
Python 3.11+ needs `venv` and `ensurepip`. Bootstrap checks Scoop's standard
MSYS2 directory and `C:\msys64`. Set `DOTFILES_MSYS_ROOT` for a custom
location (including `dot update`), or pass `-MsysRoot` for one run.

## Scripts

- `bootstrap.ps1` obtains helpers and coordinates setup in PowerShell 7.
- `scripts/dotfiles/windows/tools.ps1` runs isolated MSYS2 and prepares the renderer.
- `scripts/dotfiles/windows/bootstrap.ps1` validates the checkout and host.
- `scripts/dotfiles/windows/deploy.ps1` queries native destinations and delegates
  configuration deployment to `scripts/dotfiles.sh` and its shared backend.

## Installation flow

- Default: preview. Only `-Apply` clones and prepares `.venv`. A full Stow
  preview requires a prepared checkout.
- Standalone `-Apply` downloads the `dotfiles-next` helper archive directly.
  A local invocation uses local helpers instead.
- Reads its commit SHA from the ZIP metadata to check the checkout revision.
- Creates a normal `dotfiles-next` checkout at `$HOME\.dotfiles`.
- Checks profile destinations, competing psmux configs and native symlink permissions.
- Installs the renderer dependencies in the checkout's `.venv`.
- Validates `profiles/windows` and simulates all Stow groups before applying links.
- Generates Atuin's [Nushell integration](nushell.md) when both tools are available.

The archive and checkout revisions must match. A branch moving during download
stops setup rather than resetting the checkout. Existing checkouts keep their
changes: bootstrap does not pull, reset, stash, clean or switch them. Their
`origin` must be this repository, using a standard GitHub HTTPS or SSH address.
Lookalike hosts, other repositories and URL suffixes are rejected.

To use an existing prepared checkout, run its local
`bootstrap.ps1 -RepositoryPath <checkout>`.

File conflicts stop linking; files are not adopted or overwritten. The new
checkout and renderer can remain after a later conflict. Resolve it and rerun.
No checkpoint files or automatic elevation are involved.

## Packages

| Stow package | Managed paths |
| --- | --- |
| `powershell` | `.config/powershell`, individual profile files at locations reported by `$PROFILE` |
| `skim` | `.config/skim/dotfiles.colors` |
| `bat`, `eza` | `.config/bat/themes/Dotfiles.tmTheme`, `.config/eza/theme.yml`; [build the bat cache](../packages.md#file-previews-and-listings) once |
| `navi` | `.config/navi/cheats` only; PowerShell reads the shared sheets with skim |
| `wezterm` | `.wezterm.lua`, `.config/wezterm` |
| `wezterm-windows` | Native fonts, keys and psmux session launcher |
| `psmux` | `.tmux.conf`, `.tmux` modules, theme and native psmux helpers |
| `starship` | `.config/starship.toml` |
| `yazi` | `.config/yazi/yazi.toml`, `.config/yazi/theme.toml` |
| `vim`, `vim-windows` | `.vimrc`, `_vimrc`, native runtime overlay, `vimfiles/dotfiles-colors.vim` and `vimfiles/autoload/plug.vim` |
| `common` | `.editorconfig` (LF) |
| `opencode` | `.config/opencode/cli.json`, [CLI theme](opencode.md#theme), personal UI plugin and integrated Vim runtime |
| `atuin` | `.config/atuin/config.toml`, `.config/atuin/themes/dotfiles.toml` (local history, automatic sync disabled) |
| `nushell` | Stow link to generated Atuin integration in Nu's queried autoload directory |

Packages live under `packages/`. Yazi and Atuin inputs are composed into
`.generated/windows/` before Stow links them; inputs are not linked directly.

## Optional installations

```powershell
dot check-tools
dot guide
```

Install the applications you use. The report suggests Scoop commands;
bootstrap never runs them. [CompletionPredictor](powershell.md),
[psmux plugins](psmux.md#plugins) and [Vim plugins](vim.md) are manual.
Use `dot update` for the checkout and configuration only.

## Profile destinations

- PowerShell 7 uses the directory of `$PROFILE.CurrentUserAllHosts`.
- Windows PowerShell reports its own `$PROFILE.CurrentUserAllHosts` through a
  `powershell.exe -NoProfile` invocation.
- Stow links the individual profile entry points into these directories, including
  redirected Documents in OneDrive and paths containing spaces.
- Other configuration still targets `$HOME`. No Documents directory is replaced
  or redirected; existing unrelated files remain untouched.
- All Stow targets are simulated before any links are applied. Existing profile
  files that conflict with the links stop setup rather than being overwritten.

## Availability checks

From PowerShell:

```powershell
./scripts/dotfiles.ps1 check-tools -Profile windows
```

Missing required tools return a failure. Missing applications and optional
tools are informational. Use `.\bootstrap.ps1 -Guide` for setup tips.

## References

- [MSYS2 native symlinks](https://www.msys2.org/docs/symlinks/)
- [MSYS2 updates](https://www.msys2.org/docs/updating/)
