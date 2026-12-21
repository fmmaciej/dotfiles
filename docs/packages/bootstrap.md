# Bootstrap

## Scripts

- `bootstrap.ps1` obtains helpers and coordinates setup in PowerShell 7.
- `scripts/dotfiles/windows/tools.ps1` installs tools with Scoop and MSYS2/pacman.
- `scripts/dotfiles/windows/bootstrap.ps1` prepares the checkout and plugins.
- `scripts/dotfiles/windows/deploy.ps1` queries native destinations and delegates
  configuration deployment to `scripts/dotfiles.sh` and its shared backend.

## Installation flow

- When launched remotely, downloads the `dotfiles-next` archive directly, without
  Git or GitHub API calls. A local invocation uses local helpers instead.
- Reads its commit SHA from the ZIP metadata to check the checkout revision.
- Installs Scoop, Git and PowerShell 7; re-enters PowerShell 7 when necessary.
- Installs/updates CompletionPredictor from PowerShell Gallery for the current user.
- Creates a normal `dotfiles-next` checkout at `$HOME\.dotfiles`.
- Checks profile destinations, competing psmux configs and native symlink permissions.
- Explicitly prepares MSYS2 Python and `.venv` renderer dependencies.
- Validates `profiles/windows` and simulates all Stow groups before applying links.
- Generates Atuin's native Nushell autoload integration, without replacing Nu's
  configuration or changing the default shell.
- Installs [psmux plugins](psmux.md#plugins) and [Vim plugins](vim.md).

The archive and checkout revisions must match. A branch moving during download
stops setup rather than resetting the checkout. Existing checkouts keep their
changes: bootstrap does not pull, reset, stash, clean or switch them. Their
`origin` must be this repository, using a standard GitHub HTTPS or SSH address.
Lookalike hosts, other repositories and URL suffixes are rejected.

To use an existing prepared checkout, run its local
`bootstrap.ps1 -RepositoryPath <checkout>`.

File conflicts stop linking; files are not adopted or overwritten. Installed
tools and a new checkout can remain after a later conflict. Resolve it and rerun.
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

## Tools and MSYS2 updates

- Scoop main: Git, pwsh, MSYS2, Vim, Starship, Yazi, eza, skim, fd, bat, sd, zoxide,
  ripgrep, ffmpeg, 7zip, jq, poppler, psmux, OpenCode v2, Atuin and Nushell (`nu`).
- Scoop extras: WezTerm.
- Missing Scoop packages are installed; existing packages are updated. Already
  current packages need no action and setup continues.
- CompletionPredictor uses PowerShell 7's PSResourceGet with `CurrentUser` scope,
  not Scoop. Repository trust is accepted for this operation only; no permanent
  repository-policy change or administrator shell is required.
- If Stow is absent, MSYS2 performs full `pacman -Syu` updates before installing
  it. A core update may require rerunning bootstrap after the shell exits.
- Do not continue after a failed update or use `pacman -Sy` as a partial-upgrade
  shortcut. Scoop base upgrades and pacman updates are separate operations.
- Already installed Vim/psmux plugins are not updated or overwritten by bootstrap.
- Atuin and Nushell are updated through Scoop. Deployment refreshes the generated
  `.generated/windows/nushell/dotfiles-atuin.nu` and links it into Nu's autoload.
  Existing Nu configuration, other autoload files and history remain untouched;
  any ordinary file or foreign symlink at that active path stops installation,
  including a generated ordinary file from the previous layout.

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

From MSYS2:

```bash
bash scripts/dotfiles.sh check-tools --profile windows
```

Both only look up commands, print `OK` / `MISSING`, and return `0` / `1`.
They do not execute applications, test configuration or install tools.
The MSYS2 command checks MSYS2 utilities only; use PowerShell for native tools.

## Remote entry point (after publication)

```powershell
irm https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.ps1 | iex
```

Until `dotfiles-next` is published, run `bootstrap.ps1` from the local checkout
with `-RepositoryPath` pointing to that same checkout. Bootstrap performs real
tool setup; configuration-only preview/apply/uninstall use `scripts/dotfiles.ps1`.

## References

- [MSYS2 native symlinks](https://www.msys2.org/docs/symlinks/)
- [MSYS2 updates](https://www.msys2.org/docs/updating/)
