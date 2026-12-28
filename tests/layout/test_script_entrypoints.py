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
        for name in ('core', 'unix', 'windows'):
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

    def test_nu_frontend_preserves_arguments_and_status_without_loading_config(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / 'nu'
            exe.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 23\n')
            exe.chmod(0o755)
            args = ['install-flyline', '--profile', 'linux', '--archive', 'my release.tar.gz']
            result = subprocess.run([ROOT / 'scripts/dotfiles.sh', *args], cwd=temp, capture_output=True,
                                    env={'PATH': temp + ':/usr/bin:/bin'}, text=True)
            self.assertEqual(result.returncode, 23)
            self.assertEqual(result.stdout.splitlines(), ['--no-config-file', '--no-history',
                             str(ROOT / 'scripts/dotfiles/core/main.nu'), *args])

    def test_linux_reports_only_probe_atuin_version_and_offer_relevant_steps(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-check-') as temp:
            root = Path(temp)
            home, bin_dir = root / 'home', root / 'bin'
            home.mkdir()
            bin_dir.mkdir()
            for name in ('bash', 'dirname', 'git', 'nu'):
                (bin_dir / name).symlink_to(shutil.which(name))
            stow = bin_dir / 'stow'
            stow.write_text('#!/bin/sh\necho "stow (GNU Stow) version 2.4.1"\n')
            stow.chmod(0o755)
            programs = ('vim', 'tmux', 'starship', 'atuin', 'yazi', 'fd', 'sk',
                        'zoxide', 'navi', 'bat', 'eza', 'rg', 'sd')
            for name in programs:
                path = bin_dir / name
                path.write_text('#!/bin/sh\necho unexpected > "$HOME/app-ran"\nexit 99\n')
                path.chmod(0o755)
            (bin_dir / 'atuin').write_text(
                '#!/bin/sh\nif [ "$*" = --version ]; then echo "atuin $VERSION (GO_GIT)"; exit; fi\n'
                'echo unexpected > "$HOME/app-ran"\nexit 99\n')
            command = [str(ROOT / 'scripts/dotfiles.sh'), 'check-tools', '--profile', 'linux']
            env = {'HOME': str(home), 'PATH': str(bin_dir), 'VERSION': '18.12.1'}
            result = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.isascii())
            self.assertRegex(result.stdout, r'\[WARN\] +atuin +18.12.1, requires >= 18.18')
            self.assertRegex(result.stdout, r'\[MISSING\] +wezterm')
            for name in set(programs) - {'atuin'}:
                self.assertRegex(result.stdout, rf'\[OK\] +{name}\n')
            (bin_dir / 'yazi').unlink()
            result = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, r'\[MISSING\] +yazi')
            self.assertEqual(list(home.iterdir()), [])
            guide = [command[0], 'guide', '--profile', 'linux']
            (home / '.bash_history').write_text('echo test\n')
            output = subprocess.check_output(guide, env=env, text=True)
            self.assertIn('upgrade to >= 18.18', output)
            self.assertNotIn('atuin import', output)
            self.assertNotIn('install-flyline', output)
            self.assertNotIn('Yazi:', output)
            env['VERSION'] = '18.18.0'
            output = subprocess.check_output(guide, env=env, text=True)
            self.assertIn('atuin import bash', output)
            self.assertFalse((home / 'app-ran').exists())
            stow.unlink()
            result = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertRegex(result.stdout, r'\[MISSING\] +stow')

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
