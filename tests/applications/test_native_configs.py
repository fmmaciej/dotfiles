"""Isolated application startup and platform composition, never live sessions."""
import os
import json
from pathlib import Path
import pty
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
COLOR_DIR = ROOT / 'packages/common/.config/dotfiles/colors'


class ApplicationTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('yazi'), 'Native macOS Yazi required')
    def test_real_yazi_expands_mac_openers_without_starting_gui_apps(self):
        relative = '.config/yazi/yazi.toml'
        config = tomllib.loads(subprocess.check_output([
            'nu', '-n', '--no-history', ROOT / 'scripts/dotfiles/core/render.nu',
            ROOT / 'packages/yazi' / relative, ROOT / 'packages/yazi-mac' / relative,
        ], text=True))
        config_dir = self.home / '.config/yazi'
        config_dir.mkdir(parents=True)
        workspace = self.home / 'workspace'
        workspace.mkdir()
        entry = workspace / "file with spaces and 'quotes'.txt"
        entry.write_text('synthetic opener fixture\n')
        tools = self.home / 'tools'
        tools.mkdir()
        launcher = tools / 'open'
        launcher.write_text('#!/bin/sh\ntmp="$AUDIT_OPEN_LOG.$$"\nprintf "%s\\0" "$@" > "$tmp"\nmv "$tmp" "$AUDIT_OPEN_LOG"\n')
        launcher.chmod(0o755)
        log = self.home / 'open-arguments'
        env = {
            'HOME': str(self.home), 'PATH': str(tools) + os.pathsep + os.environ['PATH'],
            'TERM': 'xterm-256color', 'LANG': 'en_US.UTF-8',
            'XDG_CONFIG_HOME': str(self.home / '.config'),
            'XDG_DATA_HOME': str(self.home / 'data'), 'XDG_CACHE_HOME': str(self.home / 'cache'),
            'YAZI_CONFIG_HOME': str(config_dir), 'AUDIT_OPEN_LOG': str(log),
        }
        for opener, prefix in [('open', []), ('preview-pic', ['-a', 'Preview']), ('preview-vid', ['-a', 'VLC'])]:
            with self.subTest(opener=opener):
                # Exercise each actual opener through Yazi's own expansion and
                # process launcher. Only rule selection is made deterministic.
                config['open']['rules'] = [{'url': '*', 'use': opener}]
                (config_dir / 'yazi.toml').write_text(subprocess.check_output(
                    ['nu', '-n', '--no-history', '--stdin', '-c', '$in | from json | to toml'],
                    input=json.dumps(config), text=True))
                log.unlink(missing_ok=True)
                pid, master = pty.fork()
                if pid == 0:
                    os.chdir(workspace)
                    os.execvpe('yazi', ['yazi', '--client-id', str(time.time_ns()), str(entry)], env)
                output = bytearray()
                status = None
                try:
                    import fcntl
                    import struct
                    import termios
                    fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack('HHHH', 30, 120, 0, 0))
                    deadline = time.monotonic() + 15
                    next_open = time.monotonic() + 1
                    while time.monotonic() < deadline and not log.exists():
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            try:
                                chunk = os.read(master, 65536)
                            except OSError:
                                break
                            if not chunk:
                                break
                            output.extend(chunk)
                            if b'\x1b[0c' in chunk:
                                os.write(master, b'\x1b[?1;2c')
                        if time.monotonic() >= next_open:
                            os.write(master, b'o')
                            next_open = time.monotonic() + 0.5
                        finished, status_code = os.waitpid(pid, os.WNOHANG)
                        if finished:
                            status = status_code
                            break
                    self.assertTrue(log.exists(), f'Yazi did not run {opener}: {bytes(output[-1500:])!r}')
                    arguments = log.read_bytes().split(b'\0')[:-1]
                    self.assertEqual([arg.decode() for arg in arguments], prefix + [str(entry)])
                finally:
                    if status is None:
                        os.kill(pid, signal.SIGTERM)
                        os.waitpid(pid, 0)
                    os.close(master)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='df-app-', dir=os.environ.get('TMPDIR'))
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        selected = (COLOR_DIR / 'active').read_text().strip()
        self.colors = tomllib.loads((COLOR_DIR / f'{selected}.toml').read_text())
        self.env = os.environ | {'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home / '.config')}
        for name in ('TMUX', 'VIMINIT', 'EXINIT', 'VIM', 'VIMRUNTIME', 'ZDOTDIR'):
            self.env.pop(name, None)

    def package(self, name):
        shutil.copytree(ROOT / 'packages' / name, self.home, dirs_exist_ok=True)

    def render_colors(self, *formats):
        colors = json.loads(subprocess.check_output([
            'nu', '-n', '--no-history', '-c',
            'use scripts/dotfiles/core/colors.nu *; render-colors $env.COLOR_DIR | to json -r'
        ], cwd=ROOT, env=os.environ | {'COLOR_DIR': str(COLOR_DIR)}))
        target = self.home / '.config/dotfiles'
        target.mkdir(parents=True)
        for extension in formats:
            (target / f'colors.{extension}').write_text(colors[extension])

    @unittest.skipUnless(shutil.which('vim'), 'Vim required')
    def test_vim_unix_and_native_runtime_paths_keep_settings_and_plugins(self):
        self.package('vim')
        output = self.home / 'result.txt'
        for windows in (False, True):
            if windows:
                self.package('vim-windows')
                (self.home / '.vim').rename(self.home / 'vimfiles')
            expression = ("[g:dotfiles_vim_dir, string(&number), string(&scrolloff), string(&shiftwidth), "
                          "maparg('<F5>', 'n'), join(sort(keys(g:plugs)), ','), synIDattr(hlID('String'), 'fg#', 'gui')]")
            result = subprocess.run(['vim', '-N', '-n', '-i', 'NONE', '-es', '-u', str(self.home / '.vimrc'),
                                     '-c', f"call writefile({expression}, '{output}')", '-c', 'qa!'],
                                    env=self.env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = output.read_text().splitlines()
            self.assertEqual(lines[0], str(self.home / ('vimfiles' if windows else '.vim')))
            self.assertEqual(lines[1:4], ['1', '8', '4'])
            self.assertIn('strftime', lines[4])
            self.assertEqual(lines[5], 'nerdtree,vim-airline,vim-airline-themes,vim-code-dark,vim-surround')
            self.assertEqual(lines[6].lower(), self.colors['ansi'][3].lower())

    @unittest.skipUnless(shutil.which('vim'), 'Vim required')
    def test_linux_remote_vim_uses_profile_settings_without_ordinary_plugins(self):
        plugin = self.home / '.vim/plugin/ordinary.vim'
        plugin.parent.mkdir(parents=True)
        plugin.write_text('cquit 57\n')
        checkout = self.home / 'checkout with spaces'
        shutil.copytree(ROOT / 'packages/vim', checkout)
        (self.home / '.vimrc').write_text('cquit 58\n')
        for editor in ('vim', 'nvim'):
            if not shutil.which(editor):
                continue
            with self.subTest(editor=editor):
                result = subprocess.run(
                    [editor, '-n', '-i', 'NONE', '-es', '--cmd', 'let g:dotfiles_vim_remote = 1',
                     '-u', str(checkout / '.vimrc'),
                     '-c', 'if &encoding !=# "utf-8" || !&number | cquit | endif',
                     '-c', 'highlight Visual guibg=#010203', '-c', 'normal ,s',
                     '-c', 'if synIDattr(hlID("Visual"), "bg#", "gui") !=? $EXPECTED_SELECTION | cquit 59 | endif',
                     '-c', 'if !empty(synIDattr(hlID("Error"), "bg#", "gui")) | cquit 60 | endif',
                     '-c', 'qa!'],
                    env=self.env | {'LC_ALL': 'C', 'MYVIMRC': str(self.home / '.vimrc'),
                                    'EXPECTED_SELECTION': self.colors['selection_background']},
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('lua'), 'Lua required')
    def test_wezterm_platforms_keep_fonts_launchers_keys_and_focus_decorations(self):
        self.package('wezterm')
        self.render_colors('lua')
        source = r'''
local callbacks = {}
local actions = setmetatable({}, {__index = function(_, name)
  return function(value) return {name=name, value=value} end
end})
local wezterm = {home_dir=os.getenv('HOME'), action=actions,
  config_builder=function() return {} end,
  font=function(value) return value end,
  font_with_fallback=function(value) return value end,
  on=function(name, value) callbacks[name]=value end,
}
package.preload.wezterm = function() return wezterm end
package.path = wezterm.home_dir .. '/.config/wezterm/?.lua;' .. package.path
local config = dofile(wezterm.home_dir .. '/.wezterm.lua')
local palette = dofile(wezterm.home_dir .. '/.config/dotfiles/colors.lua')
if os.getenv('TEST_PLATFORM') ~= 'linux' then assert(config.font[1].family == 'SF Mono') end
assert(config.colors.background == palette.background)
assert(config.colors.tab_bar.active_tab.bg_color == palette.surface)
assert(config.colors.ansi[1] == palette.ansi[1] and config.colors.brights[8] == palette.brights[8])
assert(config.set_environment_variables.THEME_ACCENT == palette.accent)
assert(config.scrollback_lines == 100000)
if os.getenv('TEST_PLATFORM') == 'linux' then
  assert(config.default_prog == nil)
elseif os.getenv('TEST_PLATFORM') == 'mac' then
  assert(config.font_size == 14 and config.window_frame.font_size == 14)
  assert(config.default_prog[1] == '/bin/zsh')
  assert(config.keys[1].key == 'K' and config.keys[1].mods == 'CMD')
  assert(config.font[2].family == 'Symbols Nerd Font')
  assert(config.set_environment_variables.THEME_SURFACE_BG == nil)
else
  assert(config.font_size == 11 and config.window_frame.font_size == 11)
  assert(config.default_prog[1] == 'pwsh.exe')
  assert(config.default_prog[#config.default_prog]:match('psmux%-session.ps1$'))
  assert(config.font[2].family == 'JetBrains Mono')
  assert(#config.launch_menu == 1 and #config.keys == 7)
  assert(config.set_environment_variables.THEME_SURFACE_BG == palette.surface)
  assert(config.set_environment_variables.THEME_ACTIVE_FG == palette.brights[8])
end
callbacks['toggle-focus-mode']({set_config_overrides=function(_, value)
  assert(value.window_decorations == config.window_decorations)
end})
wezterm.strftime = function() return 'clock' end
wezterm.format = function(parts)
  return parts[1].Foreground.Color .. parts[3].Foreground.Color
end
local dim = palette.dim_foreground
for percent, expected in pairs({[15] = palette.brights[2], [30] = palette.brights[4], [90] = palette.foreground}) do
  wezterm.battery_info = function() return {{state_of_charge=percent/100}} end
  callbacks['update-right-status']({set_right_status=function(_, status)
    assert(status == palette.brights[5] .. dim .. expected .. dim .. ' clock ', status)
  end})
end
'''
        for platform in ('linux', 'mac', 'windows'):
            if platform != 'linux':
                self.package('wezterm-' + platform)
            result = subprocess.run(['lua', '-'], input=source, env=self.env | {'TEST_PLATFORM': platform},
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('zsh'), 'Zsh required')
    def test_zsh_git_helper_resolves_the_source_checkout(self):
        module = self.home / 'dotfiles.zsh'
        module.symlink_to(ROOT / 'packages/zsh/.config/zsh/50-dotfiles.zsh')
        result = subprocess.run(['zsh', '-f', '-c', 'source "$1"; print -r -- "$DOTFILES_REPOSITORY"',
                                 'fixture', str(module)], env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(ROOT))

    @unittest.skipUnless(shutil.which('tmux'), 'GNU tmux required')
    def test_isolated_tmux_servers_preserve_prefix_zoom_shell_and_clipboard(self):
        self.package('tmux')
        self.render_colors('tmux')
        tpm = self.home / '.tmux/plugins/tpm/tpm'
        tpm.parent.mkdir(parents=True)
        tpm.write_text('#!/bin/sh\nexit 0\n')
        tpm.chmod(0o755)
        for platform, shell in [('linux', '/bin/bash'), ('mac', '/bin/zsh'), ('wsl', '/bin/bash')]:
            if platform != 'linux':
                self.package('tmux-' + platform)
            name = 'df-' + uuid.uuid4().hex[:8]
            # Dedicated socket name; never talks to the user's tmux server.
            command = ['tmux', '-L', name]
            env = self.env | {'TMUX_TMPDIR': '/private/tmp' if os.uname().sysname == 'Darwin' else '/tmp', 'SHELL': shell}
            env['THEME_ACCENT'] = '#010101'  # An inherited terminal value no longer overrides shared colors.
            try:
                started = subprocess.run(command + ['-f', str(self.home / '.tmux.conf'),
                                         'new-session', '-d', '-s', 'fixture'], env=env,
                                         capture_output=True, text=True, timeout=10)
                self.assertEqual(started.returncode, 0, started.stderr)

                def query(*args):
                    return subprocess.check_output(command + list(args), env=env, text=True).strip()

                self.assertEqual(query('show-options', '-gv', 'prefix'), 'C-a')
                self.assertEqual(query('show-options', '-gv', 'default-shell'), shell)
                self.assertEqual(query('show-options', '-gv', 'status'), 'on')
                self.assertEqual(query('show-options', '-gv', 'status-style'),
                                 f"fg={self.colors['foreground']},bg={self.colors['background']}")
                self.assertEqual(query('show-options', '-gv', 'pane-active-border-style'), f"fg={self.colors['accent']}")
                self.assertIn('resize-pane -Z', query('list-keys', '-T', 'prefix', 'z'))
                self.assertIn('vscode-dark-modern', (self.home / '.tmux/modules/60-theme.conf').read_text())
                clipboard = query('list-keys', '-T', 'copy-mode-vi', 'y')
                self.assertIn('pbcopy' if platform == 'mac' else 'copy-selection-and-cancel', clipboard)
                if platform == 'mac':
                    self.assertEqual(query('show-options', '-gv', '@plugin'), 'tmux-plugins/tmux-urlview')
                    self.assertIn('tmux-plugins/tmux-yank', (self.home / '.tmux/modules/50-plugins.conf').read_text())
                else:
                    self.assertNotIn('@plugin', query('show-options', '-g'))
            finally:
                subprocess.run(command + ['kill-server'], env=env, capture_output=True)


if __name__ == '__main__':
    unittest.main()
