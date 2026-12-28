# Configuration installation

Use this guide to link configuration into **your own HOME**. If you have
logged in to a server and only want the settings for one session, use
[Linux over SSH](linux-remote.md) instead.

## Linux

```sh
# On a new machine, download the script into an empty working directory.
curl -fsSLO https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap.sh
bash bootstrap.sh
bash bootstrap.sh --apply
exec bash -l
```

In an existing `dotfiles-next` checkout, skip `curl` and run the included
`bootstrap.sh`. The standalone download uses `~/.dotfiles` and clones
the branch if that path is absent. Neither form pulls updates or switches
branches. A connection over SSH is fine: choose this profile when you want
the settings linked into your own HOME.

`bash bootstrap.sh --print-profile` reports the selected profile. Explicit
`--profile linux|wsl|mac` takes precedence over existing generated links,
then WSL detection, Darwin and finally Linux. `--apply` refuses to switch an
installed profile. The old checkout script `bootstrap-linux.sh` selects Linux.

Preview checks prerequisites and lists missing programs without downloading
anything. With the checkout and renderer ready, it also reports conflicts
and counts planned links. Use [manual preview](#preview-and-apply-linux)
for individual paths. `--apply` prepares `.venv`, installs the renderer
requirements there and checks all destinations before linking.

Review each `[CONFLICT]` (often `~/.bashrc` or `~/.bash_profile`), save what
you need and move conflicting files aside yourself. Rerun the preview and
`--apply` to reuse the checkout and `.venv`. Stow does not manage
`~/.bash_history`. [Importing it into Atuin](packages/atuin.md#linux-and-linux-over-ssh) is optional.

### Linux prerequisites

Choose **one** of the following sets of deployment tools. You need Python 3.11+
with venv and ensurepip, GNU Stow, Git, Bash and a filesystem supporting symlinks.
The bootstrap never runs sudo. `curl` is only needed for the standalone download.

**Ubuntu 24.04+ or Debian 12+**

```sh
sudo apt update
sudo apt install bash git stow python3 python3-venv
```

**Fedora 45**

```sh
sudo dnf install bash git-core stow python3 python3-pip
```

**Void Linux**

```sh
sudo xbps-install -S bash git stow python3 python3-pip
```

### Linux applications

```sh
bash bootstrap.sh --check-tools
# Or, from the checkout:
./scripts/dotfiles.sh check-tools --profile linux
./scripts/dotfiles.sh guide --profile linux
```

Only missing `Required` tools block setup. The full profile is linked even
when applications are missing or incompatible. `check-tools` checks `PATH`,
runs `atuin --version` and checks Flyline's platform and library, not activation.
After installing tools, start a fresh Bash. Run `dot check-tools` and `dot guide`
from any directory for updated diagnostics and tips. No need to redeploy.

Install the tools you use from your distribution or upstream releases:

- `vim`, `tmux`, `starship`, `atuin`, `yazi` and `zoxide` for editing, sessions,
  prompts, history and navigation.
- `fd`, `rg` (ripgrep), `sd`, `bat` and `eza` for search, replacement, previews
  and listings. Some distributions use `fdfind` or `batcat`; the shell expects
  `fd` and `bat`. [Build the bat cache](packages.md#file-previews-and-listings)
  once in a new configured shell.
- [Navi and skim (`sk`)](packages/flyline.md#install-on-native-linux) for the
  picker. [Flyline](packages/flyline.md) and [WezTerm](packages/wezterm.md)
  are optional. Bash can use Readline and your existing terminal.

### Fedora packages

```sh
dnf info starship yazi skim sd atuin
```

Prefer Fedora packages. If unavailable or too old, check the community
COPR builds for your Fedora release and architecture:
[Starship](https://copr.fedorainfracloud.org/coprs/seaweed/starship/),
[Yazi](https://copr.fedorainfracloud.org/coprs/lihaohong/yazi/),
[skim](https://copr.fedorainfracloud.org/coprs/sisyphus1813/skim/) and
[Atuin](https://copr.fedorainfracloud.org/coprs/zliced13/YACR/).
For example, to upgrade Atuin 18.12.1 with DNF5 and limit YACR to Atuin:

```sh
sudo dnf copr enable zliced13/YACR
sudo dnf config-manager setopt 'copr:copr.fedorainfracloud.org:zliced13:YACR.includepkgs=atuin'
sudo dnf upgrade --refresh atuin
atuin --version
```

### Manual Linux setup

To run the same steps without the bootstrap, use an existing `dotfiles-next`
checkout or clone it into an unused directory:

```sh
git clone --branch dotfiles-next https://github.com/fmmaciej/dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
```

### Prepare the renderer

From the checkout, for any local Unix profile:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/dotfiles/core/requirements-render.txt
```

### Preview and apply Linux

```sh
./scripts/dotfiles.sh check-tools --profile linux
./scripts/dotfiles.sh install --profile linux --dry-run
```

Review `LINK` and `RENDER` lines. Repeat the preview until there are no conflicts.

```sh
./scripts/dotfiles.sh install --profile linux --apply
bash -i
```

In the new shell, `dot status` should show the checkout you deployed from.
See [everyday commands](usage.md) to try the installed tools.
On emulated Fedora 45, see the [archive extraction workaround](linux-remote.md#fedora-45-archive-extraction).
The earlier smaller profile was also tested on Debian 12 ARM64. The Ubuntu
and Void package examples have not been verified end to end.

## Native Windows

Use Windows x64 with native symlink permissions (e.g. Developer Mode).
From a local checkout in non-admin PowerShell 7:

```powershell
.\bootstrap.ps1 -CheckTools
.\bootstrap.ps1
.\bootstrap.ps1 -Apply
.\bootstrap.ps1 -Guide
```

See [Windows bootstrap](packages/bootstrap.md) for prerequisites, optional
Scoop commands and standalone download. Only `-Apply` prepares the renderer
and links settings. Install applications and plugins yourself.

For configuration only, run these from the checkout:

```powershell
./scripts/dotfiles.ps1 check-tools -Profile windows
./scripts/dotfiles.ps1 install -Profile windows -DryRun
./scripts/dotfiles.ps1 install -Profile windows -Apply
```

## WSL

Work **inside WSL** in its own Linux HOME, with a separate checkout.
Any terminal works; neither WezTerm nor WSLg is required.
Use the [Linux prerequisites](#linux-prerequisites) and the same `bootstrap.sh`
download. WSL is detected automatically. To select it explicitly:

```sh
bash bootstrap.sh --profile wsl
bash bootstrap.sh --profile wsl --apply
exec bash -l
dot check-tools
dot guide
```

Install [Linux applications](#linux-applications) inside WSL. Bash 5.3 is
only needed for [Flyline](packages/flyline.md#install-on-wsl). OpenCode,
Nu and Windows interop are optional.

To reuse Windows SSH settings and host names, see [Windows integration](wsl.md).
This is a separate, optional step outside Stow.
Check [Navi with skim](packages/navi.md) with `cheats --print --query docker`.

## macOS

The shared Bash bootstrap deploys the existing Zsh profile. OpenCode is
optional. Example tools with Homebrew:

```sh
brew install git stow python bash zsh fzf fd ripgrep bat tmux vim yazi \
  urlview rtorrent cmus just rsync
brew install --cask wezterm visual-studio-code
```

Use the script from [Linux](#linux). Clone only missing dependencies:

```sh
git clone https://github.com/ohmyzsh/ohmyzsh.git "$HOME/.oh-my-zsh"
git clone https://github.com/zsh-users/zsh-autosuggestions \
  "$HOME/.oh-my-zsh/custom/plugins/zsh-autosuggestions"
git clone https://github.com/zsh-users/zsh-syntax-highlighting \
  "$HOME/.oh-my-zsh/custom/plugins/zsh-syntax-highlighting"
git clone https://github.com/tmux-plugins/tpm "$HOME/.tmux/plugins/tpm"
bash bootstrap.sh --profile mac
bash bootstrap.sh --profile mac --apply
exec zsh -l
```

In Vim run `:PlugInstall`; in tmux press `Ctrl+A`, then `I` to install TPM
plugins. Install SF Mono and Symbols Nerd Font if desired. Start WezTerm after setup.

## Updating local settings

For exact bat preview colors, [build the theme cache](packages.md#file-previews-and-listings)
in a fresh configured shell after installation or a palette change.

From local Bash, Zsh or PowerShell, review `dot status` and run `dot update`.
This pulls with `--ff-only`, prepares the renderer, checks conflicts and
redeploys the active profile. It does not update applications or share SSH.
If deployment fails after the pull, the checkout stays updated. Resolve the
conflict and rerun the local bootstrap. `dot pull` alone only runs Git.
Before removing packages or changing profiles, see [uninstall](#uninstall-and-profile-changes).

## Deployment model

Profiles are explicit package-name lists in `profiles/`. The public entry points
`scripts/dotfiles.sh` and `scripts/dotfiles.ps1` forward arguments to their
platform CLIs. The shared Python 3.11+ deployment helper uses GNU Stow with
`--no-folding` and per-file conflict checks. PowerShell queries native destinations
and invokes that same backend through MSYS2.

## Script layout

```text
scripts/
├── dotfiles.sh                 # public Unix entry point
├── dotfiles.ps1                # public Windows entry point
└── dotfiles/
    ├── core/                   # shared deployment, renderer and dependencies
    ├── unix/
    │   ├── cli.sh              # command routing
    │   ├── commands/           # individual command entry points
    │   └── lib/                # runtime and Unix tool helpers
    ├── windows/
    │   ├── cli.ps1             # command routing and validation
    │   ├── bootstrap.ps1       # checkout, host and plugin setup helpers
    │   ├── tools.ps1           # MSYS2 and renderer helpers
    │   └── deploy.ps1          # native paths and MSYS2 bridge
    └── test.py                 # portable test runner
```

The root `bootstrap.ps1` remains the Windows setup entry point.

## Setup versus deployment

The shell frontend selects `.venv/bin/python`, falling back to `python3` for
commands that need only the standard library. `DOTFILES_PYTHON` explicitly selects
another interpreter. Python must be 3.11+. Missing renderer dependencies are
reported; preview/check/uninstall never install them. Windows bootstrap explicitly
prepares the MSYS2 Python environment.

`install` and `uninstall` preview by default. Choose either `--dry-run` or
`--apply`, never both. `check-tools` accepts neither. For help:

```sh
./scripts/dotfiles.sh --help
./scripts/dotfiles.sh install --help
./scripts/dotfiles.sh uninstall --help
```

## Conflict protection

Installation checks every destination and detects collisions across the entire
profile, including file/directory collisions and redirected Windows targets.
Case-only aliases are checked using the destination's filename case policy, not
the selected profile or the staging volume. If that policy cannot be determined
for a possible collision, the installer stops rather than guessing. Collision
diagnostics identify both paths.

Ordinary files, foreign or broken symlinks, and symlinked parent directories are
conflicts. An absolute symlink is foreign even if it points to the expected
source. The diagnostic reports the exact path, observed object and expected
source. No file is adopted, removed, backed up or migrated automatically.

The manifest uses Stow's actual native filename selection, including ignore rules:
Stow first simulates each native package into a disposable empty target and the
helper records that projection. This avoids imposing the staging volume's filename
case behavior on a real target.
The same manifest supplies preview, conflict checks, install and uninstall. Native
Vim maps the entire shared `.vim/` runtime tree into `vimfiles/` on Windows.

Generated packages have an explicit file allowlist. Unexpected files, empty
directories, symlinks or Stow control files stop both install and uninstall with
an exact path; they are never cleaned up automatically. Known automatic runtime
fragments not selected for a chosen application are conflicts too (for example,
`.config/vim/platform.vim` under the `mac` or `wsl` profile). Unselected applications
are not scanned.

Both preview and apply render into disposable storage and compare GNU Stow's
simulated operations with the manifest **before publishing any active bytes,
creating active directories or applying any Stow group**. Preflight checks the
paths and sources of new links and the paths of removals; extra, missing or
ambiguous operations stop the entire command. A `.nonstow` or `.stow` marker that
blocks a planned operation is reported by its exact path and left in place.
Symlink markers in directories an effective group will visit are rejected:
their referents can change during publication or between Stow groups.

Existing generated package trees can be used for simulation because Stow checks
structure, not TOML content. Fresh packages use staged inputs; missing target
directories use disposable empty targets. Only then does apply atomically
replace changed generated files and run real Stow. Windows prepares Nu init in
temporary storage too. Preview never changes active files, links or `.generated/`
deployment outputs.

Stow options are isolated from the user's `.stowrc` and global ignore file. The
simulation protocol was verified with GNU Stow 2.4.1 and with 2.3.1 for `linux`
on Debian Bookworm. Spaces in paths are
supported; the tool rejects unrecognized diagnostics, ambiguous ` => ` link
records and Stow paths that contain line breaks rather than guessing.

The whole installation is not a filesystem transaction: a concurrent change or
I/O error after preflight can leave a partially applied operation. Stop, inspect
the exact error and rerun after resolving it; no automatic rollback is attempted.
Do not run concurrent installations into the same HOME/checkout.

## Uninstall and profile changes

From the same checkout and HOME, review the `UNLINK` and `KEEP` lines before
applying. Replace `linux` with `wsl` or `mac` for those profiles.

```sh
./scripts/dotfiles.sh uninstall --profile linux --dry-run
./scripts/dotfiles.sh uninstall --profile linux --apply
```

```powershell
./scripts/dotfiles.ps1 uninstall -Profile windows -DryRun
./scripts/dotfiles.ps1 uninstall -Profile windows -Apply
```

Uninstall uses the current profile and currently available package sources with
`stow --delete`. It never rerenders or downloads anything. Generated outputs remain
in `.generated/<profile>/`, so keep that directory and the checkout until after
uninstall. It does not discover installations from historical checkouts/profiles.
If an owned link points at a missing generated source, deployment/uninstall stops
with the missing source path. Restore it before rerunning; it does not silently
claim success or regenerate it during uninstall.

Ordinary files and foreign links are reported as `KEEP`. If Stow would remove
anything outside the manifest (for example, a dangling link into an unselected
package or a folded directory link), uninstall stops before removing any links.
Programs, plugins, histories, credentials, app data and generated files remain.
Empty real directories may remain. Uninstall does not restore previous settings.

To change profiles: uninstall the old profile, review any remaining conflicts,
then install the new profile. One profile per HOME is supported.

## Native Windows destinations

- Query PowerShell 7's `$PROFILE.CurrentUserAllHosts` and Windows PowerShell's own
  `$PROFILE.CurrentUserAllHosts`; never assume a fixed Documents directory.
- Query `$nu.data-dir/vendor/autoload` through `nu --no-config-file --commands`.
- Generate Nu integration using `atuin init nu --disable-up-arrow --disable-ai`;
  Stow links the generated result instead of writing an active user file.
- Native Vim's `vimfiles/autoload/plug.vim` links to the same vendored source as
  Unix Vim's `.vim/autoload/plug.vim`.
- MSYS2 uses `winsymlinks:nativestrict`; no junction/hardlink/copy fallback.

The adapter passes queried paths to the backend; the shell frontend is the native
entry point inside WSL. Uninstall still needs Nu and both PowerShell editions to
query their current destinations, but does not call `atuin init`.

## Development checks

For integration coverage, point `REMOTE_SSH_TEST_RUNTIME` at a trusted
matching remote-ssh checkout before running the portable suite.

```sh
node --test tests/opencode/*.test.mjs
.venv/bin/python -B scripts/dotfiles/test.py
```

Native/mock PowerShell checks live in `tests/powershell/Test-*.ps1`; execute each in
a separate `pwsh -NoProfile -File` process. Portable tests use disposable HOME and
checkout copies; they never deploy into the active HOME.
