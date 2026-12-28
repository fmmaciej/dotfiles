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
| [Nushell interactive integration](packages/nushell.md) | + | - | + | - | - |
| Finder | [skim](https://github.com/skim-rs/skim) | skim | skim | skim | [fzf](https://github.com/junegunn/fzf) |
| [Navi](packages/navi.md) | + | + | sheets only | + | - |
| [WezTerm](packages/wezterm.md) | - | + | + | - | + |
| [tmux](https://github.com/tmux/tmux) | host tmux | + | [psmux](packages/psmux.md) | + | + with TPM |
| [Vim](packages/vim.md) | host Vim | + | + | + | + |
| [bat and eza](#file-previews-and-listings) | + | + | + | + | + |
| [Yazi](packages/yazi.md) | + | + | + | + | + |
| [Atuin](packages/atuin.md) | + | + | + | + | - |
| [zoxide](https://github.com/ajeetdsouza/zoxide) | + | + | + | + | - |
| [Starship](https://starship.rs/) | + | + | + | + | - |
| [OpenCode personal UI](packages/opencode.md) | - | + | + | + | + |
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
contains color sets for terminals, prompts, pickers and command-line editors.
The default is
[`vscode-dark-modern.toml`](../packages/common/.config/dotfiles/colors/vscode-dark-modern.toml).
To add a set, copy a TOML file to a new lowercase, hyphen-separated name and edit
its colors. To select it, write its name without `.toml` on a single line in
[`colors/active`](../packages/common/.config/dotfiles/colors/active).

After changing the selection or editing the active set, run this in the full
checkout with Nushell 0.118+:

```sh
nu --no-config-file --no-history scripts/dotfiles/core/render.nu --refresh-colors
```

Commit the palette and the refreshed package files together. The renderer test
checks these files under `packages/`:

- `starship/.config/starship.toml`: only the marked palette block is generated.
  Edit prompt layout and styles outside it.
- `skim/.config/skim/dotfiles.colors`: color options for Bash and PowerShell.
  An explicit `SKIM_OPTIONS_FILE` takes precedence for normal skim use.
  [Navi](packages/navi.md#finder-behavior) loads the packaged colors separately.
- `tmux/.tmux/remote-colors.tmux`: remote tmux reads this from the checkout
  and ignores `~/.config/dotfiles/colors.tmux`. Local Stow skips it.
- `atuin/.config/atuin/themes/dotfiles.toml` and `yazi/.config/yazi/theme.toml`:
  portable themes for the remote session. Local installs render the same
  themes from the selected set on `--apply`.
- `flyline/.config/bash/flyline.colors` and
  `powershell/.config/powershell/psreadline.colors.json`: native editor settings.
  Both use the same command, quoted string, variable, keyword, comment, error
  and selection colors. Each shell classifies its own arguments and paths.
- `vim/.vim/dotfiles-colors.vim`, `bat/.config/bat/themes/Dotfiles.tmTheme`
  and `eza/.config/eza/theme.yml`: [Vim highlights](packages/vim.md#theme),
  [file previews and listings](#file-previews-and-listings).
- `opencode/.config/opencode/themes/dotfiles.json`: [OpenCode CLI theme](packages/opencode.md#theme).
  Syntax colors use the same roles as Vim and bat.

Locally, repeat the profile install with `--apply` and open a fresh shell.
On the server, run `remote-ssh update` after publication, open a new session
and reload any running remote tmux with `Ctrl+A`, then `r`.

Install reads only the selected set. A missing or invalid selection stops
installation without changing the active outputs. Uninstall does not read the
selection or rerender. Under `.generated/<profile>/`, Stow links the selected
outputs to these destinations:

| Group | Destination |
|---|---|
| `colors` | `~/.config/dotfiles/colors.lua` (WezTerm), `colors.tmux` (GNU tmux) or `colors.json` (psmux) |
| `colors-wezterm` | Linux only: `~/.config/dotfiles/colors.lua` in a separate group to preserve existing tmux links during upgrades |
| `colors-atuin` | `~/.config/atuin/themes/dotfiles.toml` |
| `colors-yazi` | `~/.config/yazi/theme.toml` |

Applications read their native outputs directly at startup.

GNU tmux and psmux read the colors even outside WezTerm. WezTerm uses bright
blue for focus, bright red/yellow for battery warnings and the dim foreground
for separators. Use a truecolor terminal to see the exact RGB values.

## File previews and listings

```sh
bat cache --build
bat --theme=Dotfiles README.md
eza --long .
```

Run the first command once per environment in a configured shell, and again
after updating the theme or bat. Open a fresh terminal or reconnect over SSH
to use `Dotfiles` automatically, including in file pickers. Until the cache
is ready, bat uses its built-in `ansi` theme. Shell startup never builds it.
`bat --cache-dir` shows the location: `dotfiles/bat` under the local cache
root, or `remote-ssh/bat` under the remote cache root. Neither is in Git.

An explicit bat theme, config or cache environment variable, or an existing
`config` in the selected bat directory, keeps control of bat. In that case
use your own cache workflow. eza reads `theme.yml` directly; `EZA_CONFIG_DIR`,
`EZA_COLORS` and `LS_COLORS` overrides are respected. Install eza separately
where it is optional. These packages do not change the default `ls` command.

## Rendered TOML

For local Stow installs, Yazi and Atuin source packages are renderer inputs,
never direct HOME links. The remote session uses the selected base files directly.
The Nushell renderer uses `from toml`, `merge deep --strategy overwrite` and `to toml`:

1. Read the base input and selected platform overlay.
2. Recursively merge tables. A scalar or complete array replaces the base value;
   arrays are never implicitly appended. Source data is not mutated.
3. Serialize deterministically and parse back to verify.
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
   Follow the [portable filename rules](installation.md#conflict-protection).
2. Add the name to relevant profiles.
3. Prefer native includes/modules for differences. Add `<name>-<platform>` only
   when there is a real difference; it must not claim a base-owned target file.
4. If a format truly requires rendering, add an explicit case in
   `scripts/dotfiles/core/profiles.nu`, plus renderer/deployment tests. There is no generic
   templating language or implicit suffix-based renderer discovery.
5. Extend the relevant tool list, app docs and tests.

Keep plugins, private overrides, histories and credentials outside package inputs.
Do not use `stow *`. Native Windows special destinations are explicit adapters,
not files copied into guessed locations. `nushell/README.md` documents its special
generated deployment and is not itself linked.
