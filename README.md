# Dotfiles

## Requirements

- **macOS, WSL and native Windows**
  - Python 3.11+
  - GNU Stow (tested with 2.4.1)
  - Symbolic link support
  - Renderer dependencies for install and preview
- **macOS:** Homebrew for the quick start.
- **WSL**
  - Setup inside WSL, using its Linux home directory
  - Flyline: x86-64, glibc 2.39+, Bash 5.3; Readline fallback
- **Native Windows**
  - Windows x64
  - Native symlink permissions (e.g. Developer Mode)
  - Non-admin bootstrap; sets up PowerShell 7 and MSYS2
- **Linux remote**
  - Bash, Git, curl, `tar`, `gzip` and a SHA-256 utility for the tool downloads.
    Skim also needs `xz` (`xz-utils` on Debian).
  - Symbolic link support and a writable home directory
  - tmux on the host if you want to use it; no Python or GNU Stow required

For the Stow profiles, Python and Stow are needed for deployment, not
application startup.

## Applications

One shared branch, application packages and explicit `mac`, `wsl` and native
`windows` profiles. GNU Stow links configuration files; platform overlays contain
only differences. Edit sources in `packages/`.

| Application | macOS | WSL | Native Windows | linux-remote |
| --- | :---: | :---: | :---: | :---: |
| [Zsh](https://zsh.sourceforge.io/) / [Oh My Zsh](https://ohmyz.sh/) | + | - | - | - |
| [Bash](https://www.gnu.org/software/bash/) / [Flyline](https://github.com/fmmaciej/flyline) | - | + | - | + (Flyline optional) |
| [PowerShell 7](https://github.com/PowerShell/PowerShell) / [PSReadLine](https://github.com/PowerShell/PSReadLine) / [CompletionPredictor](https://github.com/PowerShell/CompletionPredictor) | - | - | + | - |
| [Nushell](https://www.nushell.sh/) | - | - | + | + |
| [fzf](https://github.com/junegunn/fzf) | + | + ([skim](https://github.com/skim-rs/skim)) | + ([skim](https://github.com/skim-rs/skim)) | + ([skim](https://github.com/skim-rs/skim)) |
| [WezTerm](https://wezterm.org/) | + | - | + | - |
| [GNU tmux](https://github.com/tmux/tmux) | + | + | + ([psmux](https://github.com/psmux/psmux)) | + (config only) |
| [Zellij](https://zellij.dev/) | - | - | - | + (tool only) |
| [Vim](https://www.vim.org/) | + | + | + | + (config only) |
| [Neovim](https://neovim.io/) | - | - | - | + (tool only) |
| [Yazi](https://yazi-rs.github.io/) | + | + | + | + |
| [Atuin](https://atuin.sh/) | - | + | + | + |
| [zoxide](https://github.com/ajeetdsouza/zoxide) | - | + | - | + |
| [Starship](https://starship.rs/) | - | + | + | + |
| [Navi](https://github.com/denisidoro/navi) | - | - | - | + |
| [Git](https://git-scm.com/) | - | - | - | + (config templates) |
| [OpenSSH](https://www.openssh.com/) | - | - | - | + (config template) |
| [OpenCode](https://opencode.ai/) ([personal UI](docs/packages/opencode.md)) | + | + | + | - |
| [EditorConfig](https://editorconfig.org/) | + | + | + | - |
| [urlview](https://packages.debian.org/sid/misc/urlview) | + | - | - | - |
| [rTorrent](https://github.com/rakshasa/rtorrent) | + | - | - | - |

`+` means the profile provides configuration or integration. `-` means the
profile does not provide it, not that the application is unavailable.
`+ (tool only)` means the tool is installable without a bundled configuration.

The `linux-remote` bootstrap installs
[remote-ssh](https://github.com/fmmaciej/remote-ssh), Starship, `fd`, `sd`, `sk`,
`rg`, `eza`, `zoxide` and `bat` where supported. Its session uses the selected
application settings from the `dotfiles` checkout. The `linux-remote`
column also shows optional tools available through `remote-ssh`. See the
[remote-ssh tool profiles](https://github.com/fmmaciej/remote-ssh/blob/main/docs/install.md#local-install)
for additional standalone tools.

Nushell is optional, and the macOS tmux configuration includes TPM.
The WSL profile does not include a separate WezTerm configuration.
The Yazi configuration targets Yazi 26.9+ on the three Stow profiles.
WSL has its own Linux HOME; it is not the native Windows profile.
Remote clone examples require the branch to be published; otherwise use the local
`dotfiles-next` checkout. Never clone over an existing checkout.

## Quick start: macOS

With Homebrew available, install the tools, then clone:

```sh
brew install git stow python bash zsh fzf fd ripgrep bat tmux vim yazi \
  urlview rtorrent cmus just rsync
brew install --cask wezterm visual-studio-code
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/dotfiles/core/requirements-render.txt
```

Install OpenCode using its current supported installer and make `opencode`
available in PATH. Prepare Oh My Zsh and its two external plugins if not already
installed (these commands intentionally refuse existing destinations):

```sh
git clone https://github.com/ohmyzsh/ohmyzsh.git "$HOME/.oh-my-zsh"
git clone https://github.com/zsh-users/zsh-autosuggestions \
  "$HOME/.oh-my-zsh/custom/plugins/zsh-autosuggestions"
git clone https://github.com/zsh-users/zsh-syntax-highlighting \
  "$HOME/.oh-my-zsh/custom/plugins/zsh-syntax-highlighting"
git clone https://github.com/tmux-plugins/tpm "$HOME/.tmux/plugins/tpm"
./scripts/dotfiles.sh check-tools --profile mac
./scripts/dotfiles.sh install --profile mac --dry-run
./scripts/dotfiles.sh install --profile mac --apply
exec zsh -l
```

In Vim run `:PlugInstall`; in tmux press `Ctrl+A`, then `I` to install TPM plugins.
Install SF Mono and Symbols Nerd Font if desired. Start WezTerm after setup.

## Quick start: WSL

Run inside WSL. Install Git, GNU Stow, Python 3.11+ with venv/pip, Bash 5.3,
`bash-completion`, Starship, Atuin, fd, sd, skim (`sk`), ripgrep, bat, zoxide, Yazi,
GNU tmux, Vim, OpenCode and curl using your distribution or upstream installers.

```sh
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/dotfiles/core/requirements-render.txt
./scripts/dotfiles.sh check-tools --profile wsl
./scripts/dotfiles.sh install-flyline --profile wsl --dry-run
./scripts/dotfiles.sh install-flyline --profile wsl --apply
./scripts/dotfiles.sh install --profile wsl --dry-run
./scripts/dotfiles.sh install --profile wsl --apply
exec bash -l
```

In Vim run `:PlugInstall`. Flyline is enabled by default; Readline is the fallback.
Use `DOTFILES_ENABLE_FLYLINE=0 bash` to explicitly disable it. See
[Flyline](docs/packages/flyline.md) for keybindings and compatibility.

## Quick start: native Windows

From a local checkout:

```powershell
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
& "$HOME/.dotfiles/bootstrap.ps1" -RepositoryPath "$HOME/.dotfiles"
```

Bootstrap prepares Scoop tools, MSYS2/Stow/Python, the renderer environment,
configuration links, Nu's Atuin autoload, psmux plugins and Vim plugins. Open
WezTerm when it finishes. Existing checkouts are validated, never pulled/reset.
See [Windows bootstrap](docs/packages/bootstrap.md), including the download-only entry point.

**Until this branch is published, use the local implementation worktree instead:**

```powershell
& 'C:\path\to\dotfiles-next\bootstrap.ps1' -RepositoryPath 'C:\path\to\dotfiles-next'
```

## Quick start: Linux remote

On the target Linux host, download the bootstrap once the `dotfiles-next`
branches of both repositories are available on GitHub:

```sh
curl -fsSLo bootstrap-linux-remote.sh \
  https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap-linux-remote.sh
bash ./bootstrap-linux-remote.sh          # preview
bash ./bootstrap-linux-remote.sh --apply
"$HOME/.local/bin/remote-ssh" shell
```

The bootstrap clones tracked branches into `~/.local/share/dotfiles/` and
`~/.local/share/remote-ssh/`. `profiles/linux-remote` selects the package
directories fetched by Git. To add the default tools to an existing
installation, rerun the bootstrap with `--apply`. Install extra applications
when you need them:

```sh
"$HOME/.local/bin/remote-ssh" install atuin nu yazi
"$HOME/.local/bin/remote-ssh" shell
```

Yazi's archive requires `unzip`. Vim and GNU tmux are provided by the host;
the remote session uses their dotfiles settings without linking them into the
regular home configuration. Vim plugins are installed only when requested in
Vim with `:PlugInstall`. Bash is still the session entry point; run `nu` inside
it to enter Nushell with the profile settings.

New installs use isolated Atuin history under
`${XDG_DATA_HOME:-$HOME/.local/share}/remote-ssh/atuin/data`, without importing
ordinary shell history. When Atuin is active, Bash and Nushell use that same
database. Existing installs retain their history policy. To switch an existing
install, set `REMOTE_SSH_ATUIN_HISTORY=isolated` in the remote-ssh configuration
and open a fresh session; this does not migrate the old database.

Flyline is installed separately with `remote-ssh install flyline`. The Linux
build uses x86-64, glibc 2.39+ and Bash 5.3. When installed on a compatible
host, the profile activates it for a suitable terminal; otherwise Bash uses
Readline. Set `REMOTE_SSH_ENABLE_FLYLINE=0` to keep Readline on a compatible host.

Run `remote-ssh update` to update both checkouts, reapply the package list in
`profiles/linux-remote` and update the managed tools. The dotfiles update
requires a clean checkout and a fast-forward from its upstream. Reapply the
bootstrap to narrow a clean, matching full checkout from an earlier install.
If narrowing would remove ignored local files, it stops and reports their
directory.

For local development or forks, set `DOTFILES_REPO_URL`, `DOTFILES_BRANCH`,
`REMOTE_SSH_REPO_URL` and `REMOTE_SSH_BRANCH` before applying the bootstrap.

## Everyday commands

```sh
./scripts/dotfiles.sh install --profile mac       # preview by default
./scripts/dotfiles.sh install --profile mac --apply
./scripts/dotfiles.sh uninstall --profile mac --dry-run
./scripts/dotfiles.sh uninstall --profile mac --apply
./scripts/dotfiles.sh check-tools --profile mac
```

Native Windows equivalents:

```powershell
./scripts/dotfiles.ps1 install -Profile windows -DryRun
./scripts/dotfiles.ps1 install -Profile windows -Apply
./scripts/dotfiles.ps1 uninstall -Profile windows -Apply
./scripts/dotfiles.ps1 check-tools -Profile windows
```

`install` deploys configuration only. `check-tools` is read-only. Flyline
installation is a separate explicit command. `--apply` and `--dry-run` are mutually
exclusive. Configuration uninstall preserves programs, plugins, histories,
credentials, runtime data and generated files, removing only owned Stow links.

Conflicts report the existing path and expected source. Resolve them yourself,
then rerun; no adoption, migration or automatic cleanup is performed. Use one
profile per HOME. Existing links into old layouts also count as conflicts.

`dot ...` remains the owning checkout's Git helper, including linked worktrees.
Edits to ordinary linked files are visible immediately after application reload.
After editing Yazi/Atuin inputs, rerun `install --apply` to render their results.

See [installation](docs/installation.md) and [packages and overlays](docs/packages.md).
