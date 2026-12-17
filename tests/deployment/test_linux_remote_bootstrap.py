"""Exercise the Linux remote bootstrap with disposable Git origins and HOME."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP = ROOT / 'bootstrap-linux-remote.sh'


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dotfiles-bootstrap-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / 'home with spaces'
        self.home.mkdir()
        self.config = self.home / '.config/remote-ssh/config'
        self.env = os.environ | {
            'HOME': str(self.home),
            'XDG_CONFIG_HOME': str(self.home / '.config'),
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'DOTFILES_REPO_URL': (self.root / 'dotfiles-origin').as_uri(),
            'DOTFILES_BRANCH': 'dotfiles-next',
            'REMOTE_SSH_REPO_URL': str(self.root / 'remote-ssh-origin'),
            'REMOTE_SSH_BRANCH': 'dotfiles-next',
        }

    def git(self, worktree, *args):
        return subprocess.run(['git', '-C', str(worktree), *args], env=self.env,
                              check=True, text=True, capture_output=True).stdout.strip()

    def origin(self, name, files):
        worktree = self.root / name
        worktree.mkdir()
        self.git(worktree, 'init', '-q', '--template=', '-b', 'dotfiles-next')
        self.git(worktree, 'config', 'uploadpack.allowFilter', 'true')
        for filename, text in files.items():
            path = worktree / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            if filename.startswith('bin/'):
                path.chmod(0o755)
        self.git(worktree, 'add', '.')
        self.git(worktree, '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                 'commit', '-qm', 'Fixture')

    def bootstrap(self, *args):
        return subprocess.run(['bash', str(BOOTSTRAP), *args], env=self.env,
                              text=True, capture_output=True)

    def test_preview_works_without_origins_or_writes(self):
        result = self.bootstrap()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Install starship fd sd sk rg eza zoxide bat with remote-ssh', result.stdout)
        self.assertIn('Preview only.', result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_apply_tracks_origins_and_reuses_configuration(self):
        profile = (ROOT / 'profiles/linux-remote').read_text()
        self.origin('dotfiles-origin', {
            'profiles/linux-remote': profile,
            **{f'packages/{package}/fixture': package for package in profile.splitlines()},
            'packages/windows-only/settings': 'not part of the Linux profile\n',
        })
        self.origin('remote-ssh-origin', {
            'bin/remote-ssh': '#!/usr/bin/env bash\n'
            'printf "%s\\n" "$*" >> "$HOME/install.log"\n',
            'shell/config.lib.sh': 'remote_ssh_config_key_allowed() {\n'
            '    [[ "$1" == REMOTE_SSH_DOTFILES_DIR || "$1" == REMOTE_SSH_ATUIN_HISTORY ]]\n'
            '}\n'
            'remote_ssh_config_file_value_raw() {\n'
            '    local file="$XDG_CONFIG_HOME/remote-ssh/config" value\n'
            '    value="$(sed -n "s/^$1=//p" "$file")"\n'
            '    value="${value#\\"}"; value="${value%\\"}"\n'
            '    [[ -n "$value" ]] && printf "%s\\n" "$value"\n'
            '}\n',
            'lib/dotfiles-profile.sh': 'remote_ssh_dotfiles_profile_paths_at() {\n'
            '    printf "profiles\\n"\n'
            '    git -C "$1" show "$2:profiles/linux-remote" | sed "s@^@packages/@"\n'
            '}\n'
            'remote_ssh_dotfiles_sparse_safe() { :; }\n',
        })
        self.config.parent.mkdir(parents=True)
        self.config.write_text('REMOTE_SSH_WELCOME=0\n')
        share = self.home / '.local/share'
        dotfiles = share / 'dotfiles'
        excluded = dotfiles / 'packages/windows-only'
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(excluded.exists())
        self.assertEqual(self.git(dotfiles, 'config', 'remote.origin.partialclonefilter'),
                         'blob:none')
        self.assertEqual(self.git(dotfiles, 'sparse-checkout', 'list').splitlines(),
                          sorted([f'packages/{package}' for package in profile.splitlines()] + ['profiles']))
        self.assertIn('REMOTE_SSH_ATUIN_HISTORY=isolated', self.config.read_text().splitlines())
        # An older install already has the checkout setting but no Atuin policy.
        self.config.write_text(self.config.read_text().replace('REMOTE_SSH_ATUIN_HISTORY=isolated\n', ''))
        self.git(dotfiles, 'sparse-checkout', 'disable')
        self.assertTrue(excluded.is_dir())
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(excluded.exists())
        for checkout in ('dotfiles', 'remote-ssh'):
            self.assertEqual(self.git(share / checkout, 'rev-parse', '--abbrev-ref',
                                      '@{upstream}'), 'origin/dotfiles-next')
        self.assertEqual(self.config.read_text().splitlines(), [
            'REMOTE_SSH_WELCOME=0', '',
            f'REMOTE_SSH_DOTFILES_DIR="{share / "dotfiles"}"',
        ])
        self.assertEqual((self.home / 'install.log').read_text().splitlines(),
                         ['install --yes starship fd sd sk rg eza zoxide bat'] * 2)

    def test_foreign_checkout_is_preserved(self):
        directory = self.home / '.local/share/dotfiles'
        directory.mkdir(parents=True)
        marker = directory / 'existing'
        marker.write_text('keep\n')
        result = self.bootstrap('--apply')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'Conflicting checkout at {directory}', result.stderr)
        self.assertEqual(marker.read_text(), 'keep\n')
        self.assertFalse(self.config.exists())
