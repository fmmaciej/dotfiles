"""Exercise the public WSL command with a synthetic Windows mount."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[2] / 'scripts/dotfiles.sh'


class WslIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.home = root / 'linux home'
        self.home.mkdir()
        self.target = self.home / '.ssh'
        self.source = root / 'Windows Users' / 'Łukasz Test' / '.ssh'
        self.source.mkdir(parents=True, mode=0o700)
        self.config = self.source / 'config'
        self.config.write_text('Host demo\n    HostName demo.invalid\n')
        self.config.chmod(0o644)
        self.key = self.source / 'custom-name'
        self.key.touch(mode=0o600)
        self.env = {
            'PATH': f'{root}:/usr/bin:/bin', 'HOME': str(self.home),
            'WSL_DISTRO_NAME': 'Test',
            'MOUNT': str(self.source.parent), 'PROFILE': r'D:\Users\Łukasz Test',
        }
        (root / 'nu').symlink_to(shutil.which('nu'))
        for name, body in (
            ('powershell.exe', r'''printf '%s\r\n' "$PROFILE"'''),
            ('wslpath', '[ "$#" = 2 ] && [ "$1" = -u ] && [ "$2" = "$PROFILE" ] || exit 9\n'
                        'printf "%s\\n" "$MOUNT"'),
        ):
            exe = root / name
            exe.write_text('#!/bin/sh\n' + body + '\n')
            exe.chmod(0o755)

    def command(self, *args, profile='wsl', ok=True):
        result = subprocess.run([CLI, 'integrate-wsl', '--profile', profile, *args],
                                env=self.env, cwd=self.home, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result)
        return result

    def test_lookup_does_not_depend_on_ssh_or_apply_changes(self):
        exe = self.home.parent / 'powershell.exe'
        resolver = self.home.parent / 'getent'
        resolver.write_text('#!/bin/sh\n[ "$*" = "-A ahosts localhost" ] || exit 1\n'
                            'printf "::1 STREAM localhost\\n127.0.0.1 DGRAM\\n::1 RAW\\n"\n')
        resolver.chmod(0o755)
        exe.write_text('#!/bin/sh\nprintf "%s\\r\\n" 127.0.0.1 ::1\n')
        self.config.chmod(0o666)
        self.assertIn('sets match', self.command('--check-host', 'localhost').stdout)
        exe.write_text('#!/bin/sh\necho 192.0.2.1\n')
        self.assertIn('sets differ', self.command('--check-host', 'localhost', ok=False).stderr)
        self.command('--check-host', 'localhost', '--apply', ok=False)
        self.command('--check-host', "bad';exit", ok=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_preview_apply_and_repeat_with_windows_path_and_live_changes(self):
        for args in ([], ['--dry-run']):
            self.assertIn('LINK', self.command(*args).stdout)
            self.assertEqual(list(self.home.iterdir()), [])
        self.command('--apply')
        self.assertEqual(self.target.readlink(), self.source)
        self.assertIn('OK', self.command('--apply').stdout)
        self.config.write_text('Host demo\n    HostName updated.invalid\n')
        self.assertIn('updated.invalid', (self.target / 'config').read_text())
        self.key.chmod(0o644)
        self.command('--apply', ok=False)
        self.assertEqual(self.target.readlink(), self.source)

    def test_unsafe_key_falls_back_to_live_config_links(self):
        self.key.chmod(0o644)
        (self.source / 'config.d').mkdir()
        (self.source / 'known_hosts').touch()
        self.assertIn('Configuration only', self.command('--apply').stdout)
        self.command('--apply')
        self.assertFalse(self.target.is_symlink())
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o700)
        self.assertEqual({p.name for p in self.target.iterdir()}, {'config', 'config.d', 'known_hosts'})
        for path in self.target.iterdir():
            self.assertEqual(path.readlink(), self.source / path.name)
        self.assertEqual(self.key.stat().st_mode & 0o777, 0o644)
        if shutil.which('ssh'):
            check = subprocess.run(['ssh', '-G', '-F', self.target / 'config', 'demo'],
                                   text=True, capture_output=True)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertIn('hostname demo.invalid', check.stdout)

    def test_config_only_and_server_files_keep_private_entries_separate(self):
        for args in (['--config-only'], []):
            if not args:
                (self.source / 'Authorized_Keys').touch(mode=0o600)
            self.command('--apply', *args)
            self.assertFalse(self.target.is_symlink())
            self.assertEqual(list(self.target.iterdir()), [self.target / 'config'])
            (self.target / 'config').unlink()
            self.target.rmdir()

    def test_conflict_checked_before_any_link_is_created(self):
        self.target.mkdir(mode=0o700)
        (self.source / 'known_hosts').touch()
        local = self.target / 'known_hosts'
        local.write_text('keep\n')
        self.assertIn('Conflict', self.command('--apply', ok=False).stderr)
        self.assertEqual(list(self.target.iterdir()), [local])
        self.assertEqual(local.read_text(), 'keep\n')

    def test_rejects_foreign_and_broken_links(self):
        self.target.symlink_to(self.home / 'elsewhere')
        self.command('--apply', ok=False)
        self.assertEqual(self.target.readlink(), self.home / 'elsewhere')
        self.target.unlink()
        self.target.mkdir(mode=0o700)
        (self.target / 'config').symlink_to(self.key)
        self.command('--apply', ok=False)
        self.assertEqual((self.target / 'config').readlink(), self.key)

    def test_unsafe_modes_and_linked_sources_leave_home_empty(self):
        self.source.chmod(0o777)
        self.command('--apply', ok=False)
        self.source.chmod(0o700)
        self.config.chmod(0o666)
        self.command('--apply', ok=False)
        self.config.chmod(0o600)
        (self.source / 'config.d').mkdir()
        (self.source / 'config.d' / 'entry').symlink_to(self.config)
        self.command('--apply', ok=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_wrong_profile_invalid_modes_and_missing_windows_home(self):
        self.command('--apply', profile='linux', ok=False)
        self.command('--dry-run', '--apply', ok=False)
        self.command('--a', ok=False)
        self.env['MOUNT'] = str(self.home / 'missing')
        self.command('--apply', ok=False)
        self.env['MOUNT'] = str(self.home)
        self.command('--apply', ok=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_rejects_overlapping_or_writable_linux_home_before_linking(self):
        self.home.chmod(0o777)
        self.command('--apply', ok=False)
        self.assertFalse(self.target.is_symlink())
        self.home.chmod(0o700)
        alias = self.home / 'windows-ssh'
        alias.symlink_to(self.source)
        for home in (self.source, alias):
            self.env['HOME'] = str(home)
            for mode in ('--dry-run', '--apply'):
                with self.subTest(home=home, mode=mode):
                    self.command(mode, ok=False)
                    self.assertFalse(os.path.lexists(self.source / '.ssh'))

    def test_executable_unknown_file_prevents_whole_directory_link(self):
        self.key.chmod(0o700)
        self.command('--apply')
        self.assertFalse(self.target.is_symlink())
        self.assertEqual((self.target / 'config').readlink(), self.config)
        self.assertEqual(self.key.stat().st_mode & 0o777, 0o700)
