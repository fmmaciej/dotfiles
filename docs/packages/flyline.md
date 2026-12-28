# Flyline on Linux and WSL

Flyline adds Vim-style editing to interactive Bash. The `linux`, `linux-remote`
and `wsl` profiles select its loader. Installing the library is optional.
On **x86-64 Linux, glibc 2.39+ and Bash 5.3** with a compatible terminal,
a new shell tries to activate the installed library automatically. Otherwise
Bash can use Readline. For a server, use [remote installation](../linux-remote.md#add-tools).

- Source: <https://github.com/fmmaciej/flyline/tree/remote-ssh-vim>
- Commit: `d037c075ed30a61080873985ea2621d743ddfc64`
- Release: `remote-ssh-v1.10.0-pr974.aae68bb4.r5-linux.1`
- Artifact: `flyline-1.10.0-pr974.aae68bb4.r5-x86_64-unknown-linux-gnu.tar.gz`

## Install on native Linux

First deploy the [Linux profile](../installation.md#linux). From the
checkout, install Navi and skim separately on x86-64 Linux. The example uses
curl, GNU tar, gzip, xz, findutils and GNU coreutils. Flyline is optional.

If GNU tar reports `Function not implemented` on nested paths in an emulated
container, see the [Fedora 45 workaround](../linux-remote.md#fedora-45-archive-extraction).

```bash
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  curl -fL https://github.com/denisidoro/navi/releases/download/v2.23.0/navi-v2.23.0-x86_64-unknown-linux-musl.tar.gz -o "$work/navi.tar.gz"
  curl -fL https://github.com/skim-rs/skim/releases/download/v5.9.0/skim-x86_64-unknown-linux-musl.tar.xz -o "$work/sk.tar.xz"
  echo "de1ab4c6a0e53e3ed7850048ddd622b830b5aee2dc8ad8f0925f1fbf79e01eef  $work/sk.tar.xz" | sha256sum -c -
  tar -xzf "$work/navi.tar.gz" -C "$work"
  tar -xJf "$work/sk.tar.xz" -C "$work"
  mkdir -p "$HOME/.local/bin"
  for app in navi sk; do
    install -m755 "$(find "$work" -type f -name "$app" -print -quit)" "$HOME/.local/bin/$app"
  done
)
```

For Flyline, also check the Bash and glibc requirements above and install
diffutils and grep. Run the same checksum-verifying helper used by WSL:

```bash
dot install-flyline --apply
bash -i
```

In the new shell [try the Navi picker](navi.md) and
[check the editor](#start-and-verify). Omit `--apply` for a preview. Before
loading the new Bash config, use `./scripts/dotfiles.sh install-flyline --profile linux --apply` from the checkout.
Both Linux and WSL support `--archive` as shown below.

## Install on WSL

Install the published release:

```bash
bash "$HOME/.dotfiles/scripts/dotfiles.sh" install-flyline --profile wsl --apply
```

The installer verifies the SHA-256 embedded in the script. It needs GNU coreutils
(including `sha256sum`), `cmp` from **`diffutils`**, `tar`, `gzip` and `grep`.
Downloading the asset also requires `curl`. Minimal Fedora images may need
`sudo dnf install diffutils` to provide `cmp`; the package is also named
`diffutils` on Ubuntu, Debian and Void Linux. Flyline activates when a new
interactive Bash loads the configuration.

For an offline install or testing **before publication**, transfer the prepared
archive to WSL and pass its path. The same hardcoded checksum is still required:

```bash
bash "$HOME/.dotfiles/scripts/dotfiles.sh" install-flyline --profile wsl --apply \
  --archive /path/to/flyline-1.10.0-pr974.aae68bb4.r5-x86_64-unknown-linux-gnu.tar.gz
```

Installation uses `${XDG_DATA_HOME:-$HOME/.local/share}/dotfiles/flyline/`: a
directory named by the archive SHA-256 and an atomically switched `current`
symlink. Existing library bytes are never overwritten, even on reinstall.
Unrelated files and unmanaged links are refused. Use the same `XDG_DATA_HOME`
for installation and shell startup. No PATH executable is installed.

## Start and verify

After deploying the local Linux or WSL profile and installing the library,
start a new interactive Bash in that environment:

```bash
bash
printf 'editor=%s history=%s flyline=%s\n' \
  "$_DOTFILES_LINE_EDITOR" "$_DOTFILES_HISTORY_BACKEND" "$_DOTFILES_FLYLINE_STATE"
```

Expect `editor=flyline` and `flyline=active`. In remote Bash, inspect
`REMOTE_SSH_FLYLINE_STATE` and `REMOTE_SSH_FLYLINE_REASON` instead.
Try the [short editing test](../usage.md#history-and-line-editing).
For a deeper check, test Escape, insert/Normal mode,
motions/counts, `dw`/`cw`, yank/paste, undo, Normal-mode Ctrl-R redo, dot-repeat,
`k`/`j` history, `/`/`?`, Tab completion, Ctrl-C, empty Ctrl-D and prompt redraw.
Repeat inside tmux. This is an experimental Vim PR port, not full Vim emulation.

Atuin retains history storage/hooks when its preexec backend is available;
otherwise Bash history remains active. Insert-mode Ctrl-R uses Atuin (unless
`ATUIN_NOBIND`) or skim when available. It edits rather than immediately executes
the selection. Normal-mode Ctrl-R remains redo. Flyline's own JSONL history,
tutorial, automatic suggestions, flycomp, animations and mouse capture are off.
Starship remains the prompt owner. Flyline itself does not import or sync history.

Flyline reads the [shared palette](../packages.md#shared-terminal-colors) from
`flyline.colors` next to the Bash loader. Each line is a literal `set-style`
argument. Nested brackets and quotes cycle through four colors. A missing
palette leaves the editor's built-in styles in place. Start a new Bash after
updating the palette.

Flyline loads by default in supported interactive sessions. Missing libraries or
unsupported terminals/hosts retain Readline; existing editors are left in control.
Ordinary load/settings errors restore Readline; a failed unload reports `rollback-failed`.
A native crash cannot be caught by shell fallback.

```bash
DOTFILES_ENABLE_FLYLINE=0 bash
# Emergency bypass of all startup files:
bash --noprofile --norc -i
```

To keep Flyline disabled, set `export DOTFILES_ENABLE_FLYLINE=0` before `.bashrc`,
for example in your existing `.profile`. `rc` does not change
the selected editor/backend or load twice. New releases affect new shells only.

## Publish the prepared release yourself

The locally prepared assets and publication instructions are in the ignored
`dist/flyline/` directory, including `RELEASE.md`, `SHA256SUMS`, license notices,
and a source snapshot. Nothing is uploaded automatically. Use the exact tag,
asset name and bytes above: changing the archive requires updating the installer's
SHA-256. Do not replace an already published asset or rewrite an existing tag.

The fork distinguishes MIT source and GPLv3 distributed binaries/combined Bash
works. The prepared binary archive includes both license texts; source and build
details accompany the release. Keep those files and notices when distributing.
Container results do not qualify Windows interoperability or the actual WSL host.

## Prepared build — 2026-11-13

The Linux library was built with Rust 1.99.1 and tested in a Linux amd64 container
(emulated on ARM), with glibc 2.41 and Bash 5.3.0. Actual library loading, command
execution, Vim change/undo/redo, `rc`, exit status and unload-to-Readline checks
passed in a PTY. The binary archive's SHA-256 is
`4c671e22ed701893163f9cbd3a7d2f54d7e3584f23b8d83825e06d7750be131e`.

35 fixture tests passed on both hosts and 28 WSL OpenCode tests passed. The
source archive includes locked dependency sources/notices; offline Cargo metadata
resolved all 279 packages without network access. See `VERIFICATION.md` in the
[published release](https://github.com/fmmaciej/flyline/releases/tag/remote-ssh-v1.10.0-pr974.aae68bb4.r5-linux.1)
for limits. Actual WSL/Atuin/Starship/tmux testing remains pending.

## Fedora 45 compatibility

The pinned library works with Bash 5.3.15 and glibc 2.44 in the Stow `linux`
profile and both remote entry points. Use `Esc` and `i` to switch editing
modes, including in tmux. Disabling Flyline restores Readline.
These results do not establish native WSL activation.
