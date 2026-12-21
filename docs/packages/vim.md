# Vim

## Linux and Linux over SSH

Use `v file` in Bash. In Vim, `,s` reloads the [shared vimrc](../../packages/vim/.vimrc).
Run `:PlugInstall` to install plugins. Local Vim uses `~/.vim/plugged`.
The remote session uses host Vim with the selected package's `.vimrc` and
vim-plug, storing plugins in `${XDG_DATA_HOME:-$HOME/.local/share}/remote-ssh/vim/plugged`.

## Windows files and plugins

- Entry points: `.vimrc` and `_vimrc`.
- vim-plug: `$HOME/vimfiles/autoload/plug.vim`.
- Plugins: `$HOME/vimfiles/plugged`.
- Bootstrap installs the five configured plugins; it does not update existing ones.
- CodeDark, Airline, surround, NERDTree and the existing editing settings are kept.

## Clipboard

On builds with clipboard support, the configuration requests the system clipboard:

```vim
set clipboard=unnamed,unnamedplus
```

No extra leader+p mapping is needed.

## Theme

Vim loads CodeDark when installed or its default theme otherwise. It then
applies the [shared palette](../packages.md#shared-terminal-colors) to syntax,
line numbers, search, selection and errors. The background stays transparent.
The same highlights work before `:PlugInstall` and on a remote host.
Use `,s` after a palette update; in remote Vim and Neovim this reloads
the selected checkout's `.vimrc`.
