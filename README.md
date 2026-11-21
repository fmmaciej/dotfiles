# Dotfiles

One shared branch, application packages and explicit `mac`, `wsl` and native
`windows` profiles. GNU Stow links configuration files; platform overlays contain
only differences. Edit sources in `packages/`.

| Profile | Environment |
| --- | --- |
| `mac` | Zsh/Oh My Zsh, fzf, WezTerm, GNU tmux/TPM, Vim, Yazi, urlview, rTorrent |
| `wsl` | Bash/Flyline, skim, Atuin, zoxide, Starship, GNU tmux, Vim, Yazi |
| `windows` | PowerShell 7/PSReadLine/CompletionPredictor, skim, Atuin, WezTerm, psmux, Vim, Yazi, optional Nushell |

All profiles include EditorConfig and the [personal OpenCode UI](docs/opencode.md).
The Yazi configuration targets Yazi 26.9+ on all three platforms.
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
.venv/bin/python -m pip install -r scripts/dotfiles/requirements-render.txt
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
Flyline's pinned binary requires x86_64 Linux with glibc 2.39+.

```sh
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/dotfiles/requirements-render.txt
./scripts/dotfiles.sh check-tools --profile wsl
./scripts/dotfiles.sh install-flyline --profile wsl --dry-run
./scripts/dotfiles.sh install-flyline --profile wsl --apply
./scripts/dotfiles.sh install --profile wsl --dry-run
./scripts/dotfiles.sh install --profile wsl --apply
exec bash -l
```

In Vim run `:PlugInstall`. Flyline is enabled by default; Readline is the fallback.
Use `DOTFILES_ENABLE_FLYLINE=0 bash` to explicitly disable it. See
[Flyline](docs/flyline.md) for keybindings and compatibility.

## Quick start: native Windows

Use regular, non-administrator PowerShell on Windows x64. Enable Windows Developer
Mode if permitted by your policy: deployment requires real symlinks.

From a local checkout:

```powershell
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
& "$HOME/.dotfiles/bootstrap.ps1" -RepositoryPath "$HOME/.dotfiles"
```

Bootstrap prepares Scoop tools, MSYS2/Stow/Python, the renderer environment,
configuration links, Nu's Atuin autoload, psmux plugins and Vim plugins. Open
WezTerm when it finishes. Existing checkouts are validated, never pulled/reset.
See [Windows bootstrap](docs/bootstrap.md), including the download-only entry point.

**Until this branch is published, use the local implementation worktree instead:**

```powershell
& 'C:\path\to\dotfiles-next\bootstrap.ps1' -RepositoryPath 'C:\path\to\dotfiles-next'
```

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

See [installation](docs/installation.md), [packages and overlays](docs/packages.md),
[implementation plan](docs/dotfiles-next-plan.md), and
[verification results](docs/dotfiles-next-verification.md).
