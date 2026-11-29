"""Public wrappers keep routing, argument boundaries and failure statuses."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ScriptEntrypointTests(unittest.TestCase):
    def test_responsibilities_have_separate_directories(self):
        directory = ROOT / 'scripts/dotfiles'
        self.assertEqual({p.name for p in directory.iterdir() if p.is_file()}, {'test.py'})
        for name in ('core', 'unix', 'windows', 'build'):
            self.assertTrue((directory / name).is_dir(), name)
        self.assertFalse((directory / 'windows/dotfiles.ps1').exists())

    def test_unix_public_help_keeps_its_entrypoint_and_errors(self):
        entry = ROOT / 'scripts/dotfiles.sh'
        for args in ([], ['--help'], ['-h']):
            result = subprocess.run([str(entry), *args], cwd=ROOT / 'tests',
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f'Usage: {entry} COMMAND', result.stdout)
        result = subprocess.run([str(entry), 'not a command'], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Unknown command: not a command.', result.stderr)

    def test_unix_runtime_finds_checkout_venv_and_preserves_override(self):
        runtime = ROOT / 'scripts/dotfiles/unix/lib/runtime.sh'
        env = os.environ.copy()
        env.pop('DOTFILES_PYTHON', None)
        expected = ROOT / '.venv/bin/python'
        for override in (None, '/explicit interpreter/with spaces'):
            with self.subTest(override=override):
                if override:
                    env['DOTFILES_PYTHON'] = override
                result = subprocess.run(
                    ['bash', '-c', 'source "$1"; printf "%s\\n%s\\n" "$dotfiles" "$python"',
                     'runtime-test', str(runtime)],
                    cwd=ROOT / 'tests', env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                directory, interpreter = result.stdout.splitlines()
                self.assertEqual(directory, str(ROOT / 'scripts/dotfiles'))
                if override:
                    self.assertEqual(interpreter, override)
                elif os.access(expected, os.X_OK):
                    self.assertEqual(Path(interpreter).resolve(), expected.resolve())
                else:
                    self.assertEqual(interpreter, 'python3')

    @unittest.skipUnless(shutil.which('pwsh'), 'PowerShell required')
    def test_windows_public_help_and_validation(self):
        entry = ROOT / 'scripts/dotfiles.ps1'
        for args in ([], ['-Help'], ['-h'], ['help']):
            result = subprocess.run(['pwsh', '-NoProfile', '-File', str(entry), *args],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Usage: ./scripts/dotfiles.ps1', result.stdout)
        result = subprocess.run(['pwsh', '-NoProfile', '-File', str(entry), 'install',
                                 '-DryRun', '-Apply'], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('mutually exclusive', result.stderr)

    @unittest.skipUnless(shutil.which('pwsh'), 'PowerShell required')
    def test_windows_wrapper_preserves_named_arguments_and_exit_status(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-cli-') as temp:
            root = Path(temp) / 'checkout with spaces'
            cli = root / 'scripts/dotfiles/windows/cli.ps1'
            cli.parent.mkdir(parents=True)
            entry = root / 'scripts/dotfiles.ps1'
            shutil.copyfile(ROOT / 'scripts/dotfiles.ps1', entry)
            cli.write_text(
                'param($Command, $Profile, [switch] $DryRun, $MsysRoot)\n'
                'Write-Output "$Command|$Profile|$DryRun|$MsysRoot"\nexit 23\n')
            result = subprocess.run(
                ['pwsh', '-NoProfile', '-File', str(entry), 'install', '-Profile', 'windows',
                 '-DryRun', '-MsysRoot', 'C:/MSYS with spaces'],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 23, result.stderr)
            self.assertEqual(result.stdout.strip(), 'install|windows|True|C:/MSYS with spaces')


if __name__ == '__main__':
    unittest.main()
