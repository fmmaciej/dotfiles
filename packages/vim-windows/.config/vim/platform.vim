" Native Vim uses vimfiles; Neovim retains its own data directory.
if !has('nvim')
  let g:dotfiles_vim_dir = expand('~/vimfiles')
endif
