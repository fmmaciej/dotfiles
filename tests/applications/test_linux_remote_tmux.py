"""Load the same tmux source tree with and without a remote checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[2]
TMUX = shutil.which('tmux')


@unittest.skipUnless(TMUX, 'tmux required')
class LinuxRemoteTmuxTests(unittest.TestCase):
    def test_shared_config_resolves_modules_and_reload(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-tmux-') as temp:
            root = Path(temp)
            launcher = root / 'remote-ssh'
            launcher.write_text('#!/bin/sh\nexec cat\n')
            launcher.chmod(0o755)
            for remote in (False, True):
                with self.subTest(remote=remote):
                    home = root / ('remote-home' if remote else 'native-home')
                    home.mkdir()
                    palette = home / '.config/dotfiles/colors.tmux'
                    palette.parent.mkdir(parents=True)
                    colors = ''.join(f'set -g @{key} "#010203"\n' for key in
                                     ('fg', 'bg', 'dimfg', 'active_fg', 'accent', 'border', 'surface'))
                    palette.write_text(colors + 'set -g @ordinary_home_loaded startup\n')
                    source = root / 'checkout with spaces' if remote else home
                    shutil.copytree(ROOT / 'packages/tmux', source, dirs_exist_ok=True)
                    shared = ROOT / 'packages/common/.config/dotfiles/colors'
                    name = (shared / 'active').read_text().strip()
                    selected = tomllib.loads((shared / f'{name}.toml').read_text())
                    accent = selected['accent'] if remote else '#010203'
                    env = os.environ | {'HOME': str(home), 'SHELL': '/bin/sh'}
                    for key in ('DOTFILES_TMUX_HOME', 'REMOTE_SSH_TMUX_SHELL', 'TMUX',
                                'TMUX_PANE'):
                        env.pop(key, None)
                    if remote:
                        env['DOTFILES_TMUX_HOME'] = str(source)
                        env['REMOTE_SSH_TMUX_SHELL'] = str(launcher)
                    tmux = [TMUX, '-L', f'dotfiles-test-{uuid.uuid4().hex[:8]}']
                    try:
                        subprocess.run([*tmux, '-f', str(source / '.tmux.conf'),
                                        'new-session', '-d'], env=env, check=True,
                                       text=True, capture_output=True)
                        prefix = subprocess.check_output([*tmux, 'show-options', '-gv', 'prefix'],
                                                         env=env, text=True).strip()
                        self.assertEqual(prefix, 'C-a')
                        binding = subprocess.check_output([*tmux, 'list-keys', '-T', 'prefix', 'r'],
                                                          env=env, text=True)
                        self.assertIn(str(source / '.tmux.conf'), binding)
                        default_command = subprocess.check_output(
                            [*tmux, 'show-options', '-gv', 'default-command'],
                            env=env, text=True)
                        self.assertEqual('REMOTE_SSH_TMUX_SHELL' in default_command, remote)
                        for phase in ('startup', 'reload'):
                            if phase == 'reload':
                                palette.write_text(colors + 'set -g @ordinary_home_loaded reload\n')
                                if remote:
                                    # Simulate updating just the portable checkout.
                                    portable = source / '.tmux/remote-colors.tmux'
                                    portable.write_text(portable.read_text().replace(accent, '#123456'))
                                    accent = '#123456'
                                subprocess.run([*tmux, 'source-file', str(source / '.tmux.conf')],
                                               env=env, check=True, capture_output=True)
                            marker = subprocess.check_output(
                                [*tmux, 'show-options', '-gqv', '@ordinary_home_loaded'],
                                env=env, text=True).strip()
                            self.assertEqual(marker, '' if remote else phase)
                            border = subprocess.check_output(
                                [*tmux, 'show-options', '-gv', 'pane-active-border-style'],
                                env=env, text=True).strip()
                            self.assertEqual(border, f'fg={accent}', phase)
                            status = subprocess.check_output(
                                [*tmux, 'show-options', '-gv', 'status-style'],
                                env=env, text=True).strip()
                            expected = (f"fg={selected['foreground']},bg={selected['background']}"
                                        if remote else 'fg=#010203,bg=#010203')
                            self.assertEqual(status, expected, phase)
                    finally:
                        subprocess.run([*tmux, 'kill-server'], env=env, capture_output=True)
