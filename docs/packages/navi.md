# Navi and skim

```bash
navi --print --query docker
```

In the configured Bash, pick **List running containers**. `--print` returns
`docker ps` for review. Without `--print`, Navi can execute the selection.
`cheats` is a short name for `navi`.

Install [locally on Linux](flyline.md#install-on-native-linux), [in WSL](../installation.md#wsl) or
[through remote-ssh](../linux-remote.md#add-tools), then open a fresh Bash.
`type navi` should identify the shell function, not just an executable.
`command -v sk` should resolve the skim binary.

## Windows PowerShell

```powershell
cheats docker
cheats --print --query docker
```

Both open skim and **print** the selected example. `Esc` cancels. Windows
links only the shared `.cheat` files, without installing Navi, fzf or a Bash
adapter. The picker searches tags, descriptions and command text. It preserves
multiline examples and leaves `<parameters>` literal. It never runs the
snippet or its `$` suggestion providers. Some examples require Bash or
Linux tools; use WSL for full Navi behavior.

## Add a cheatsheet

Edit a `.cheat` file in the [shared directory](../../packages/navi/.config/navi/cheats/)
or create one following [docker.cheat](../../packages/navi/.config/navi/cheats/docker.cheat).
For example:

```text
% system

# Show the kernel release
uname -r
```

Reapply Stow for new local files. For the server, publish the change and
update the selected checkout. Bash prepends the package's `cheats/` to
`NAVI_PATH` while preserving other directories. It does not copy the files.

## Finder behavior

[`init.bash`](../../packages/navi/.config/navi/init.bash) defaults `NAVI_FINDER`
to `skim`. An explicit environment value takes precedence over the YAML
finder. Only Navi and its children use the private fzf-protocol adapter
backed by `sk`. `navi --finder fzf` explicitly requests a real fzf binary.
Calling a bare Navi executable with `--finder skim` does not load the adapter.

The picker uses `--height=40% --reverse --border` and the
[shared colors](../packages.md#shared-terminal-colors). It ignores the caller's
`SKIM_DEFAULT_OPTIONS` and `SKIM_OPTIONS_FILE` so options such as `--print-query`
cannot add lines to Navi's result. Use Navi's `--fzf-overrides`
or `--fzf-overrides-var` for its picker. Quote placeholders such as
`"<directory>"` to keep a parameter in one shell argument. Nested Navi
commands run inside the original process tree inherit the adapter; commands
printed and executed later do not inherit that private context.
