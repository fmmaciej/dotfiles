"""Local Linux setup with an offline Git origin and disposable HOME."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class LinuxBootstrapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dotfiles-native-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.script = self.root / 'bootstrap-linux.sh'
        shutil.copyfile(ROOT / self.script.name, self.script)
        self.home = self.root / 'home with spaces'
        self.home.mkdir()
        self.repo = self.home / '.dotfiles'
        self.origin = self.root / 'origin'
        self.env = {
            'HOME': str(self.home), 'PATH': os.environ['PATH'], 'TMPDIR': str(self.root),
            'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_ALLOW_PROTOCOL': 'file', 'GIT_CONFIG_COUNT': '1',
            'GIT_CONFIG_KEY_0': f'url.{self.origin.as_uri()}.insteadOf',
            'GIT_CONFIG_VALUE_0': 'https://github.com/fmmaciej/dotfiles.git',
        }

    def bootstrap(self, *args, success=True):
        result = subprocess.run(['bash', self.script, *args], cwd=self.home, env=self.env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_bad_arguments_and_missing_prerequisites_never_clone(self):
        self.bootstrap('--dry-run', '--apply', success=False)
        self.bootstrap('--aply', success=False)
        (self.root / 'bash').symlink_to(shutil.which('bash'))
        self.env['PATH'] = str(self.root)
        output = self.bootstrap('--apply', success=False)
        for program in ('git', 'stow', 'python3'):
            self.assertIn(f'MISSING {program}', output)
        self.assertEqual(list(self.home.iterdir()), [])

    @unittest.skipUnless(shutil.which('stow'), 'GNU Stow required')
    def test_preview_conflict_retry_and_repeat_without_application_installs(self):
        self.assertIn('Preview only', self.bootstrap())
        self.assertEqual(list(self.home.iterdir()), [])
        self.origin.mkdir()

        def git(*args):
            subprocess.run(['git', *args], cwd=self.origin, env=self.env, check=True, capture_output=True)

        git('init', '-q', '--template=', '-b', 'dotfiles-next')
        shutil.copytree(ROOT / 'scripts', self.origin / 'scripts')
        # A Bash-only fixture exercises real Stow without needing the TOML writer or PyPI.
        (self.origin / 'scripts/dotfiles/core/requirements-render.txt').write_text('--no-index\n')
        (self.origin / 'profiles').mkdir()
        (self.origin / 'profiles/linux').write_text('bash\n')
        package = self.origin / 'packages/bash'
        package.mkdir(parents=True)
        (package / '.bashrc').write_text('# managed\n')
        (package / '.inputrc').write_text('# second file\n')
        git('add', '.')
        git('-c', 'user.name=Test', '-c', 'user.email=test@example.test', 'commit', '-qm', 'Fixture')

        rc = self.home / '.bashrc'
        rc.write_text('# original\n')
        self.assertIn('.bashrc', self.bootstrap('--apply', success=False))
        self.assertEqual(rc.read_text(), '# original\n')
        self.assertFalse((self.home / '.inputrc').is_symlink())
        self.assertTrue((self.repo / '.venv/pyvenv.cfg').is_file())
        rc.rename(self.home / 'saved')
        self.origin.rename(self.root / 'offline')
        for _ in range(2):
            self.assertIn('Linux settings installed', self.bootstrap('--apply'))
            self.assertTrue(rc.is_symlink())
            self.assertEqual(rc.resolve(), self.repo / 'packages/bash/.bashrc')
            self.assertEqual((self.home / 'saved').read_text(), '# original\n')

    @unittest.skipUnless(shutil.which('stow'), 'GNU Stow required')
    def test_existing_unrelated_directory_is_not_adopted(self):
        self.repo.mkdir()
        marker = self.repo / 'mine'
        marker.write_text('keep')
        self.assertIn('Expected a dotfiles-next', self.bootstrap('--apply', success=False))
        self.assertEqual(list(self.repo.iterdir()), [marker])
        self.assertEqual(marker.read_text(), 'keep')
