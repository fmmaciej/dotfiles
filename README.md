# Dotfiles

One set of application settings on `dotfiles-next`, used two ways:
open a temporary Bash session on a server, or link the settings into your
own HOME with GNU Stow.

## Supported platforms

| Where you work | Profile | What to use |
|---|---|---|
| Linux over SSH | `linux-remote` | [Portable session](docs/linux-remote.md), no Stow, Python or sudo required |
| Your own Linux machine | `linux` | [Bash and Stow](docs/installation.md#linux), optional WezTerm |
| Native Windows | `windows` | [PowerShell and psmux](docs/installation.md#native-windows) |
| WSL | `wsl` | [Bash CLI in the Linux HOME](docs/installation.md#wsl), optional [Windows integration](docs/wsl.md) |
| macOS | `mac` | [Zsh, fzf and tmux with TPM](docs/installation.md#macos) |

## Quick start: Linux remote

After logging in, use the [current bootstrap](docs/linux-remote.md#first-install)
on the server. It prepares both dotfiles and [remote-ssh](https://github.com/fmmaciej/remote-ssh).
For an older installation, [migrate before the first update](docs/linux-remote.md#upgrading-an-older-installation).

```sh
bash ./bootstrap-linux-remote.sh          # preview
bash ./bootstrap-linux-remote.sh --apply  # install after review
"$HOME/.local/bin/remote-ssh" shell
```

On later visits only the last command is needed. `exit` returns to the
original shell. The session reads settings from the checkout without
replacing your usual startup files.

## Quick start: Linux

For your own HOME, [install the prerequisites and prepare the renderer](docs/installation.md#linux).
From the local checkout:

```sh
./scripts/dotfiles.sh check-tools --profile linux
./scripts/dotfiles.sh install --profile linux --dry-run
./scripts/dotfiles.sh install --profile linux --apply
```

Resolve any conflicts before applying. Stow links settings; install
applications separately. See [Navi, skim and Flyline](docs/packages/flyline.md#install-on-native-linux).

## Everyday commands

| In Bash | Action |
|---|---|
| `y`, `z`, `zi` | Browse files and jump to a directory |
| `navi --print --query docker` | Pick a command without executing it |
| `dot status` | Check the dotfiles checkout used by this shell |
| `rc` | Reload shell definitions |
| `remote-ssh update check` | Check the remote installation for updates |

## Repository structure

- [`profiles/`](profiles/) selects packages for each environment.
- [`packages/`](packages/) contains the files to edit. A profile variant holds only differences.
- [`scripts/`](scripts/) deploys local profiles. `.generated/` holds local outputs.
- [`bootstrap-linux-remote.sh`](bootstrap-linux-remote.sh) prepares the two remote checkouts.

## Documentation

- [Linux over SSH: installation, upgrades and recovery](docs/linux-remote.md)
- [Everyday usage and shortcuts](docs/usage.md)
- [Local installation, conflicts and removal](docs/installation.md)
- [Application matrix, packages and overlays](docs/packages.md)
