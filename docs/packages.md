# Packages and overlays

`profiles/mac`, `profiles/linux`, `profiles/wsl`, and `profiles/windows` list
one package per line.
Blank lines and `#` comments are allowed. Duplicate/missing packages, wrong-platform
overlays, missing bases, file collisions and simultaneous GNU tmux/psmux are errors.

`profiles/linux-remote` selects the package directories in the sparse checkout
for the Git-based [Linux remote setup](linux-remote.md).
Both session entry points require `bash` and load `packages/bash/.bashrc`
directly. `bash-linux-remote` is a single overlay (the suffix is
`linux-remote`); it supplies remote aliases and process integrations.
Selected application packages are read in place. No renderer or Stow runs
on the server. `navi` owns its cheatsheets and the private skim adapter;
`flyline` owns the editor settings. See [installation](packages/flyline.md).

## What each profile provides

The [profile files](../profiles/) define the actual selection. A `+` below
means settings or shell integration, not necessarily an installed program.
`-` means no integration in that profile. Remote tools are managed separately
by [remote-ssh](https://github.com/fmmaciej/remote-ssh/tree/dotfiles-next).

| Application | Linux remote | Linux | Windows | WSL | macOS |
|---|---|---|---|---|---|
| [Bash](https://www.gnu.org/software/bash/) / [Flyline](packages/flyline.md) | + | + | - | + | - |
| [Zsh](https://zsh.sourceforge.io/) / [Oh My Zsh](https://ohmyz.sh/) | - | - | - | - | + |
| [PowerShell 7, PSReadLine, CompletionPredictor](packages/powershell.md) | - | - | + | - | - |
| [Nushell](packages/nushell.md) | + | - | + | - | - |
| Finder | [skim](https://github.com/skim-rs/skim) | skim | skim | skim | [fzf](https://github.com/junegunn/fzf) |
| [Navi](packages/navi.md) | + | + | sheets only | + | - |
| [WezTerm](packages/wezterm.md) | - | + | + | - | + |
| [tmux](https://github.com/tmux/tmux) | host tmux | + | [psmux](packages/psmux.md) | + | + with TPM |
| [Vim](packages/vim.md) | host Vim | + | + | + | + |
| [Yazi](packages/yazi.md) | + | + | + | + | + |
| [Atuin](packages/atuin.md) | + | + | + | + | - |
| [zoxide](https://github.com/ajeetdsouza/zoxide) | + | + | + | + | - |
| [Starship](https://starship.rs/) | + | + | + | + | - |
| [OpenCode personal UI](packages/opencode.md) | - | - | + | + | + |
| [EditorConfig](https://editorconfig.org/) linked in HOME | - | + | + | + | + |
| [urlview](https://packages.debian.org/sid/misc/urlview) / [rTorrent](https://github.com/rakshasa/rtorrent) | - | - | - | - | + |

Remote Neovim and Zellij are optional tools, not separate configuration
packages. Git and OpenSSH setup templates still belong to `remote-ssh`.

## Where to make a change

| Change | Edit | Pick it up |
|---|---|---|
| A Vim mapping for all profiles | [`vim/.vimrc`](../packages/vim/.vimrc) | `,s` in Vim or reopen it |
| A new shared shell function | [`bash/.bashrc`](../packages/bash/.bashrc) | Open a fresh Bash |
| A remote alias or process integration | [`bash-linux-remote`](../packages/bash-linux-remote/.config/bash/remote/) | Open a new remote session |
| Yazi sorting or Atuin search | The application's base TOML, or only its profile difference | Reapply local Stow output; remote reads selected sources directly |
| A cheatsheet | [Navi's `cheats/`](../packages/navi/.config/navi/cheats/) | Run Navi again; deploy new files locally first |

Keep application settings with the application. Bash owns what must happen
in the current shell: `y` changes its directory, `z` and `zi` navigate, and
hooks connect history and the prompt. The remote runtime validates the
selection and starts Bash. It does not keep a second copy of the settings.
For key bindings and reload behavior, see [everyday usage](usage.md).

## Native composition

Each package mirrors HOME. Shared packages own common files, and
`<application>-<platform>` owns only distinct files consumed by that application:

- Vim's shared `.vimrc` sources `.config/vim/platform.vim` before plugin bootstrap;
  `vim-windows` supplies the runtime-directory difference and `_vimrc`.
- WezTerm loads shared appearance/palette and then
  `.config/wezterm/platform.lua` for native fonts, keys and launchers.
- GNU tmux sources `.tmux/platform.conf` last for shell, clipboard and Mac TPM.
  Native psmux has its own `psmux` package and keeps the `.tmux.conf` target.
- Zsh loads Mac environment/login fragments from `zsh-mac`; interactive modules
  stay in `zsh`. Bash sources the separate `flyline` package's loader.
  The native Linux profile uses the shared `bash` package without `wsl-open`;
  WSL keeps the helper at its existing source and installed paths.
- `common` owns EditorConfig and [shared terminal colors](#shared-terminal-colors);
  `urlview` owns `.urlview`.

OpenCode, Starship and vendored Vim plugin bootstrap each have one shared source.
The OpenCode manifest retains the base branch's `^2.2.7` peer dependency range;
the plugin implementation, identity and storage keys are unchanged.

## Shared terminal colors

[`packages/common/.config/dotfiles/colors/`](../packages/common/.config/dotfiles/colors/)
contains color sets for WezTerm, GNU tmux and psmux. The default is
[`vscode-dark-modern.toml`](../packages/common/.config/dotfiles/colors/vscode-dark-modern.toml).
To add a set, copy a TOML file to a new lowercase, hyphen-separated name and edit
its colors. To select it, write its name without `.toml` on a single line in
[`colors/active`](../packages/common/.config/dotfiles/colors/active). The selection
is shared by the Stow profiles in the checkout; each installed profile is updated
the next time it is applied.

Install reads only the selected set. A missing or invalid selection stops
installation without changing the active outputs. Uninstall does not read the
selection or rerender. Install renders only the native files selected by the
profile: `colors.lua` for WezTerm,
`colors.tmux` for GNU tmux and `colors.json` for psmux. Outputs are linked under
`~/.config/dotfiles/` from `.generated/<profile>/colors/`. On native Linux
`colors.lua` uses `.generated/linux/colors-wezterm/` so existing `colors.tmux`
links can stay in place during upgrades. No Python is needed
to read those outputs at application startup. The remote tmux session uses
the packaged theme defaults and ignores `~/.config/dotfiles/colors.tmux`.

Applications still define their own styles. GNU tmux and psmux read the colors
directly, including when launched outside WezTerm. Vim, OpenCode, Starship and
Yazi keep their existing themes. After editing a set or `colors/active`, run
the profile install with `--apply`, then reload the relevant application configuration.

## Rendered TOML

For local Stow installs, Yazi and Atuin source packages are renderer inputs,
never direct HOME links. The remote session uses the selected base files directly.
The small renderer uses stdlib `tomllib` and pinned `tomli-w==1.2.0`:

1. Read the base input and selected platform overlay.
2. Recursively merge tables. A scalar or complete array replaces the base value;
   arrays are never implicitly appended. Source data is not mutated.
3. Serialize deterministically in source insertion order and parse back to verify.
4. On apply only, publish under `.generated/<profile>/<application>/` and link with
   Stow. Comments remain in source, not in the generated TOML except its header.

For example, edit `packages/atuin/.config/atuin/config.toml` for all Atuin profiles;
edit `packages/atuin-wsl/.config/atuin/config.toml` only for WSL presentation.
Rerun the affected local profile's `install --apply` after changing renderer inputs.

Yazi 26.9+ is supported on every profile. Shared sorting uses `sort_sensitive`;
Mac openers use Yazi's escaped `%s1` file placeholder, retaining system `open`,
Preview and VLC and the existing image/video rules. Do not restore legacy `$0`
placeholders or `case_sensitive`.

Do not add files or Stow control files to generated package directories. Their
explicit expected structure is validated before any publication/linking; even
unexpected empty directories are reported for manual resolution, not removed.

## Adding an application

For example, if an application called `example` reads `~/.config/example/config`
and supports including `platform.conf`, the layout for a Windows-only difference is:

```text
packages/example/.config/example/config
packages/example-windows/.config/example/platform.conf
```

Select `example` in each relevant profile. In `profiles/windows` include both
`example` and `example-windows`. The base uses the application's optional
include mechanism, so other platforms do not need empty overrides. If the
application is also used remotely, point it at its selected checkout files;
adding it to `profiles/linux-remote` alone does not make it read them.

1. Add `packages/<name>/` with the application's expected HOME-relative files.
2. Add the name to relevant profiles.
3. Prefer native includes/modules for differences. Add `<name>-<platform>` only
   when there is a real difference; it must not claim a base-owned target file.
4. If a format truly requires rendering, add an explicit entry to `RENDERED` in
   `scripts/dotfiles/core/deploy.py`, plus renderer/deployment tests. There is no generic
   templating language or implicit suffix-based renderer discovery.
5. Extend the relevant tool list, app docs and tests.

Keep plugins, private overrides, histories and credentials outside package inputs.
Do not use `stow *`. Native Windows special destinations are explicit adapters,
not files copied into guessed locations. `nushell/README.md` documents its special
generated deployment and is not itself linked.
