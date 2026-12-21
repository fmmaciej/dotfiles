" --- ~/.vimrc ---

" VimPlug bootstrap
let s:remote = get(g:, 'dotfiles_vim_remote', 0)
if s:remote
  " -u does not populate MYVIMRC. Reload this checkout, never the account vimrc.
  let $MYVIMRC = expand('<sfile>:p')
  set encoding=utf-8
  for s:ordinary_path in [expand('~/.vim'), expand('~/.vim/after')]
    execute 'set runtimepath-=' . fnameescape(s:ordinary_path)
    execute 'set packpath-=' . fnameescape(s:ordinary_path)
  endfor
  let s:runtime_dir = fnamemodify(resolve(expand('<sfile>:p')), ':h') . '/.vim'
  let s:data_dir = empty($XDG_DATA_HOME) ? expand('~/.local/share') : $XDG_DATA_HOME
  let s:vim_dir = s:data_dir . '/remote-ssh/vim'
elseif has('nvim')
  let s:vim_dir = stdpath('data') . '/site'
else
  let s:vim_dir = expand('~/.vim')
endif
let g:dotfiles_vim_dir = s:vim_dir
if !s:remote && filereadable(expand('~/.config/vim/platform.vim'))
  source ~/.config/vim/platform.vim
endif
let s:vim_dir = g:dotfiles_vim_dir
if !s:remote
  let s:runtime_dir = s:vim_dir
endif

let s:plug_file = s:runtime_dir . '/autoload/plug.vim'
let s:plugged_dir = s:vim_dir . '/plugged'

execute 'set runtimepath^=' . fnameescape(s:runtime_dir)
execute 'set runtimepath+=' . fnameescape(s:runtime_dir . '/after')

if !s:remote && empty(glob(s:plug_file))
  silent execute '!curl -fLo ' . shellescape(s:plug_file) . ' --create-dirs https://raw.githubusercontent.com/junegunn/vim-plug/master/plug.vim'
  autocmd VimEnter * PlugInstall --sync | source $MYVIMRC
endif

call plug#begin(s:plugged_dir)
  Plug 'vim-airline/vim-airline'
  Plug 'vim-airline/vim-airline-themes'
  Plug 'tomasiser/vim-code-dark'
  Plug 'tpope/vim-surround'
  Plug 'preservim/nerdtree'
  " Plug 'w0rp/ale'
  " Plug 'junegunn/fzf'
  " Plug 'ervandew/supertab'
call plug#end()

" Kolorowanie
syntax on
filetype plugin indent on
set termguicolors
" vscode colorscheme
if !empty(globpath(&runtimepath, 'colors/codedark.vim'))
  colorscheme codedark
else
  colorscheme default
endif
" vscode airline
let g:airline_theme = 'codedark'
" dziedziczenie tła:
hi Normal guibg=NONE ctermbg=NONE
let s:palette = s:runtime_dir . '/dotfiles-colors.vim'
if filereadable(s:palette)
  execute 'source ' . fnameescape(s:palette)
endif

" Podstawy
set nocompatible
set number
" set relativenumber
set numberwidth=4
set scrolloff=8
set linebreak
set showbreak=↪\
if !s:remote
  set textwidth=100
endif
set showmatch
set mouse=a

" Szukanie
set hlsearch
set smartcase
set ignorecase
set incsearch

" Wcięcia
set autoindent
set smartindent
set shiftwidth=4
set softtabstop=4
set expandtab      " spacje zamiast tabów

" Undo / backspace
set undolevels=1000
set backspace=indent,eol,start

" Schowek systemowy dla y/p, bez dodatkowego prefiksu.
set clipboard=unnamed,unnamedplus

" --- Kursor tylko w Vim:
"  Normal = blok,
"  Insert = "beam"
if !has('nvim')
  " Normal/Visual/Command: migający blok
  let &t_EI = "\e[1 q"
  " Insert/Replace: beam
  let &t_SI = "\e[5 q"
endif

" Neovim handles bracketed paste and no longer supports pastetoggle.
if !has('nvim')
  set pastetoggle=<F2>
endif

" Timeouty dla ESC
if s:remote
  set nomodeline
  set tabstop=4
  set colorcolumn=100
  set list
else
  set ttimeout
  set ttimeoutlen=10
endif

" Znaki niewidoczne
set listchars=tab:»\ ,trail:·,extends:>,precedes:<,space:·

" Mapy
let mapleader=","
nnoremap <leader>s :execute 'source ' . fnameescape($MYVIMRC)<CR>
nnoremap <F5> "=strftime("%c")<CR>P
inoremap <F5> <C-R>=strftime("%c")<CR>
