# Dotfiles

Use `linux` for a permanent setup in your own HOME, even over SSH.
Use `linux-remote` for a portable Bash session that leaves your usual
startup files in place.

## Choose a profile

| Profile | Shell | Setup requirements |
|---|---|---|
| [linux](docs/installation.md#linux) | Bash | Bash, Git, GNU Stow, Nushell 0.118+ |
| [wsl](docs/installation.md#wsl) | Bash | Same as Linux, inside WSL with its own Linux HOME |
| [mac](docs/installation.md#macos) | Zsh | Same as Linux for setup; Bash runs the bootstrap |
| [windows](docs/packages/bootstrap.md) | PowerShell 7 | Windows x64, Git, `pwsh`, `powershell.exe`, native Nushell 0.118+, MSYS2 with GNU Stow |
| [linux-remote](docs/linux-remote.md#first-install) | Bash | Bash, Git with sparse checkout, curl, tar, gzip, xz, `sha256sum` or `shasum`, standard Unix tools |

## Configure your own HOME

Start in an empty directory. If you're already in a `dotfiles-next`
checkout, skip the download. The first run previews setup. Applying it
prepares the checkout, checks for conflicts and links settings with GNU Stow.
Your HOME must support symlinks.

**Install applications yourself.** Only missing tools in `Required` block
setup. [Nushell](docs/packages/nushell.md) runs local deployment scripts;
your interactive shell stays the same. OpenCode is optional.

### Linux, WSL and macOS

```sh
curl -fsSLO https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.sh
bash bootstrap.sh
bash bootstrap.sh --apply
```

`bash bootstrap.sh --print-profile` shows the detected profile. Existing
dotfiles links take precedence over OS detection. To choose explicitly, add
`--profile linux`, `--profile wsl` or `--profile mac` to both commands.
Apply refuses to switch an [installed profile](docs/installation.md#uninstall-and-profile-changes).

### Native Windows

Use non-admin PowerShell 7 with native symlinks enabled. The report
suggests [Scoop commands](docs/packages/bootstrap.md) but never runs them.

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.ps1 -OutFile bootstrap.ps1
.\bootstrap.ps1
.\bootstrap.ps1 -Apply
```

## Start a portable Linux session

Run these commands on the server. The bootstrap prepares a separate checkout and
installs CLI tools with [remote-ssh](https://github.com/fmmaciej/remote-ssh).
No sudo, Stow, Nushell or Python is required. For an older installation,
[migrate before updating](docs/linux-remote.md#upgrading-an-older-installation).

```sh
curl -fsSLO https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap-linux-remote.sh
bash bootstrap-linux-remote.sh
bash bootstrap-linux-remote.sh --apply
"$HOME/.local/bin/remote-ssh" shell
```

On later visits run only the last command. `exit` returns to your usual shell.

## Manage dotfiles

After setup, restart your shell. Run `dot` from any directory.
**Local** means `linux`, `wsl`, `mac` or `windows`. In `linux-remote`,
`dot` only forwards Git commands; use `remote-ssh` for updates.

| Command | Profiles | Action |
|---|---|---|
| `dot status` | All | Inspect the checkout used by this shell |
| `dot pull --ff-only` | Local | Pull Git changes only |
| `dot update` | Local | Fast-forward and redeploy settings without updating applications |
| `dot check-tools` | Local | Report missing tools and optional applications |
| `dot guide` | Local | Show setup tips |
| `dot install-flyline` | Linux, WSL | Preview the optional [Vim-style Bash editor](docs/packages/flyline.md); add `--apply` to install |
| `dot wsl` | WSL | Preview [Windows SSH sharing](docs/wsl.md); add `--apply` to create links |
| `dot wsl --config-only --apply` | WSL | Share SSH configuration and known hosts, keeping keys separate |
| `dot wsl --check-host NAME` | WSL | Compare Windows and WSL name resolution without changing SSH |
| `remote-ssh update check` | Linux remote | Check for portable session updates |

## Repository structure

- [`bootstrap.sh`](bootstrap.sh), [`bootstrap.ps1`](bootstrap.ps1) and
  [`bootstrap-linux-remote.sh`](bootstrap-linux-remote.sh) are the setup entry points.
- [`profiles/`](profiles/) lists packages for each environment.
- [`packages/`](packages/) contains shared settings and profile-specific differences.
- [`scripts/`](scripts/) deploys local profiles. `.generated/` holds local outputs.

## Documentation

- [Linux over SSH: installation, upgrades and recovery](docs/linux-remote.md)
- [Everyday usage and shortcuts](docs/usage.md)
- [Local installation, conflicts and removal](docs/installation.md)
- [Application matrix, packages and overlays](docs/packages.md)
