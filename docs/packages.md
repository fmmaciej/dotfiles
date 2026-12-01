# Packages and overlays

`profiles/mac`, `profiles/wsl`, and `profiles/windows` list one package per line.
Blank lines and `#` comments are allowed. Duplicate/missing packages, wrong-platform
overlays, missing bases, file collisions and simultaneous GNU tmux/psmux are errors.

`profiles/linux-remote` selects the package directories in the sparse checkout
for the Git-based [Linux remote setup](../README.md#quick-start-linux-remote).
The shell uses the Starship and tmux configuration when those packages are
selected.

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
is shared by all profiles in the checkout; each installed profile is updated
the next time it is applied.

Install reads only the selected set. A missing or invalid selection stops
installation without changing the active outputs. Uninstall does not read the
selection or rerender. Install renders only the native files selected by the
profile: `colors.lua` for WezTerm,
`colors.tmux` for GNU tmux and `colors.json` for psmux. Outputs are linked under
`~/.config/dotfiles/` from `.generated/<profile>/colors/`. No Python is needed
to read those outputs at application startup.

Applications still define their own styles. GNU tmux and psmux read the colors
directly, including when launched outside WezTerm. Vim, OpenCode, Starship and
Yazi keep their existing themes. After editing a set or `colors/active`, run
the profile install with `--apply`, then reload the relevant application configuration.

## Rendered TOML

Yazi and Atuin source packages are renderer inputs, never direct HOME links.
The small renderer uses stdlib `tomllib` and pinned `tomli-w==1.2.0`:

1. Read the base input and selected platform overlay.
2. Recursively merge tables. A scalar or complete array replaces the base value;
   arrays are never implicitly appended. Source data is not mutated.
3. Serialize deterministically in source insertion order and parse back to verify.
4. On apply only, publish under `.generated/<profile>/<application>/` and link with
   Stow. Comments remain in source, not in the generated TOML except its header.

For example, edit `packages/atuin/.config/atuin/config.toml` for all Atuin profiles;
edit `packages/atuin-wsl/.config/atuin/config.toml` only for WSL presentation.
Rerun profile `install --apply` after changing renderer inputs.

Yazi 26.9+ is supported on every profile. Shared sorting uses `sort_sensitive`;
Mac openers use Yazi's escaped `%s1` file placeholder, retaining system `open`,
Preview and VLC and the existing image/video rules. Do not restore legacy `$0`
placeholders or `case_sensitive`.

Do not add files or Stow control files to generated package directories. Their
explicit expected structure is validated before any publication/linking; even
unexpected empty directories are reported for manual resolution, not removed.

## Adding an application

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
