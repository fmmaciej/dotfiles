"""AC-001: build and trace the exact data-only pilot package."""
import gzip
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
BUILDER = 'scripts/dotfiles/build/build-linux-remote.py'
RENDERER = 'scripts/dotfiles/core/render-config.py'
PROFILE = 'profiles/linux-remote'
OID = '0123456789abcdef0123456789abcdef01234567'
NATIVE_TMUX = 'packages/tmux/.tmux'
THEME = 'themes/vscode-dark-modern'
COLOR_SOURCE = 'packages/common/.config/dotfiles/colors'
EXACT_MEMBERS = {
    'linux-remote-package.v1',
    'config/starship.toml',
    'config/tmux/tmux.conf',
    'config/tmux/modules/00-core.conf',
    'config/tmux/modules/10-keys.conf',
    'config/tmux/modules/20-copy-paste.conf',
    'config/tmux/modules/30-mouse.conf',
    'config/tmux/modules/60-theme.conf',
    f'config/tmux/{THEME}/skel.tmux',
    f'config/tmux/{THEME}/colors.tmux',
    f'config/tmux/{THEME}/styles.tmux',
    'config/tmux/palette.tmux',
}


class LinuxRemotePackageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='df-package-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.checkout = self.work / 'checkout'
        for source in ('packages/common', 'packages/starship', 'packages/tmux'):
            shutil.copytree(ROOT / source, self.checkout / source)
        for source in (BUILDER, RENDERER, PROFILE):
            target = self.checkout / source
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source, target)
        self.home = self.work / 'unrelated HOME'
        self.home.mkdir()
        home_palette = self.home / '.config/dotfiles/colors.tmux'
        home_palette.parent.mkdir(parents=True)
        home_palette.write_text('set -g @accent "#000001"\n')
        self.env = {'HOME': str(self.home), 'PATH': os.environ['PATH'],
                    'XDG_CONFIG_HOME': str(self.home / '.config')}
        self.output = self.work / 'linux-remote-config.tar.gz'

    def build(self, oid=OID, output=None):
        return subprocess.run(
            [sys.executable, str(self.checkout / BUILDER), '--runtime-commit', oid,
             '--output', str(self.output if output is None else output)],
            cwd=self.work, env=self.env, capture_output=True, text=True, timeout=10)

    def members(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        with tarfile.open(self.output, 'r:gz') as archive:
            return {entry.name: archive.extractfile(entry).read() for entry in archive}

    def test_exact_reproducible_regular_ustar_members(self):
        # Ordinary package content outside the allowlist is not carried along.
        (self.checkout / 'packages/tmux/.tmux/platform.conf').write_text('run-shell false\n')
        (self.checkout / 'packages/starship/.config/extra.toml').write_text('irrelevant = true\n')
        before = set(self.checkout.rglob('*'))
        members = self.members()
        self.assertEqual(set(members), EXACT_MEMBERS)
        self.assertEqual(members['linux-remote-package.v1'], b'format=1\nruntime_commit=' + OID.encode() + b'\n')

        sample = self.output.read_bytes()
        self.assertEqual(sample[:8], b'\x1f\x8b\x08\x00\x00\x00\x00\x00')
        raw = gzip.decompress(sample)
        end = 0
        with tarfile.open(self.output, 'r:gz') as archive:
            entries = archive.getmembers()
            self.assertEqual(len(entries), 12)
            for entry in entries:
                self.assertEqual(entry.type, tarfile.REGTYPE)
                self.assertEqual(entry.mode, 0o644)
                self.assertEqual((entry.uid, entry.gid, entry.uname, entry.gname, entry.mtime), (0, 0, '', '', 0))
                self.assertEqual(entry.offset, end)  # No hidden tar extension records.
                self.assertEqual(raw[end + 257:end + 265], b'ustar\x0000')
                end = entry.offset_data + 512 * ((entry.size + 511) // 512)
        self.assertGreaterEqual(len(raw) - end, 1024)
        self.assertEqual(set(raw[end:]), {0})

        # Host file modes and mtimes, HOME and the output basename do not enter
        # the archive. Building also must not create any files in the checkout.
        starship = self.checkout / 'packages/starship/.config/starship.toml'
        starship.chmod(0o700)
        os.utime(starship, (1_234, 1_234))
        self.env['HOME'] = str(self.work / 'missing-home')
        second = self.work / 'alternative.tar.gz'
        result = self.build(output=second)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sample, second.read_bytes())
        self.assertEqual(set(self.checkout.rglob('*')), before)

    def test_trace_shared_copies_and_narrow_tmux_rewrites(self):
        members = self.members()
        self.assertEqual(members['config/starship.toml'],
                         (ROOT / 'packages/starship/.config/starship.toml').read_bytes())
        for unchanged in ('modules/10-keys.conf', 'modules/20-copy-paste.conf', 'modules/30-mouse.conf',
                          f'{THEME}/skel.tmux'):
            with self.subTest(unchanged=unchanged):
                self.assertEqual(members[f'config/tmux/{unchanged}'],
                                 (ROOT / NATIVE_TMUX / unchanged).read_bytes())

        prefix = b'source-file "${LINUX_REMOTE_TMUX_CONFIG_GLOB}/'
        for relative, includes in [
            ('tmux.conf', [f'modules/{name}.conf' for name in
                           ('00-core', '10-keys', '20-copy-paste', '30-mouse', '60-theme')]),
            ('modules/60-theme.conf', [f'{THEME}/skel.tmux', f'{THEME}/colors.tmux']),
            (f'{THEME}/colors.tmux', [f'{THEME}/styles.tmux']),
        ]:
            native = (ROOT / ('packages/tmux/.tmux.conf' if relative == 'tmux.conf'
                              else f'{NATIVE_TMUX}/{relative}')).read_bytes()
            for include in includes:
                native = native.replace(b'source-file ~/.tmux/' + include.encode() + b'\n',
                                        prefix + include.encode() + b'"\n')
            config = members[f'config/tmux/{relative}']
            if relative == 'tmux.conf':
                native = native[:native.index(b'# Platform shell')]
                self.assertTrue(config.startswith(native))
                self.assertNotIn(b'platform.conf', config)
                self.assertIn(b'set -g default-shell /bin/sh\n', config)
                self.assertIn(b'set -g default-command \'exec "$LINUX_REMOTE_LAUNCHER" shell\'\n', config)
            elif relative == 'modules/60-theme.conf':
                self.assertEqual(config, native.replace(b'set -as terminal-features ', b'set -asq terminal-features '))
            else:
                self.assertEqual(config, native)
        core = members['config/tmux/modules/00-core.conf']
        native_core = (ROOT / NATIVE_TMUX / 'modules/00-core.conf').read_bytes()
        bindings = [line for line in core.splitlines(keepends=True) if line.startswith(b'bind r ')]
        self.assertEqual(len(bindings), 1)
        command = shlex.split(bindings[0].decode('ascii'))
        self.assertEqual(command[:3], ['bind', 'r', 'if-shell'])
        self.assertEqual(command[4:], ['display-message "tmux.conf reloaded"',
                                       'display-message "tmux.conf reload refused"'])
        guard = command[3]
        self.assertIn('p="${LINUX_REMOTE_TMUX_RELOAD-}"', guard)
        self.assertIn('/*/.local/share/linux-remote/runtime/*', guard)
        self.assertIn('[ ! -L "$d" ] && [ -d "$d" ]', guard)
        self.assertTrue(guard.endswith('|| exit 1; exec "$p"'))
        self.assertNotIn('#{', guard)
        self.assertNotIn('$(', guard)
        subprocess.run(['/bin/sh', '-n', '-c', guard], env=self.env, check=True, timeout=10)
        self.assertEqual(core, native_core.replace(
            b'bind r source-file ~/.tmux.conf \\; display-message "tmux.conf reloaded"\n',
            bindings[0],
        ).replace(b'set -g allow-passthrough ', b'set -gq allow-passthrough '
                  ).replace(b'set -s extended-keys ', b'set -sq extended-keys '))
        self.assertIn(b'set -g prefix C-a\n', core)
        native_styles = (ROOT / NATIVE_TMUX / THEME / 'styles.tmux').read_bytes()
        self.assertEqual(members[f'config/tmux/{THEME}/styles.tmux'],
                         prefix + b'palette.tmux"\n' + b''.join(native_styles.splitlines(keepends=True)[3:-1]))

    def test_palette_uses_shared_selector_and_renderer_not_home_or_other_formats(self):
        colors = self.checkout / COLOR_SOURCE
        selected = (colors / 'vscode-dark-modern.toml').read_text()
        (colors / 'active').write_text('selected\n')
        (colors / 'selected.toml').write_text(selected.replace('#007acc', '#123456'))
        (colors / 'vscode-dark-modern.toml').write_text('not valid TOML')
        palette = self.members()['config/tmux/palette.tmux']
        renderer = runpy.run_path(str(ROOT / RENDERER))['render_colors']
        self.assertEqual(palette, renderer(colors, {'tmux'})['tmux'].encode())
        self.assertIn(b'colors/selected.toml', palette)
        self.assertIn(b'@accent "#123456"', palette)

    def test_invalid_arguments_and_existing_destination(self):
        for oid in ('', 'deadbeef', OID.upper(), 'z' * 40, OID + '\n'):
            with self.subTest(runtime_commit=oid):
                result = self.build(oid)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('40 lowercase hexadecimal digits', result.stderr)
                self.assertFalse(self.output.exists())
        result = subprocess.run([sys.executable, str(self.checkout / BUILDER), '--runtime-commit', OID],
                                cwd=self.work, env=self.env, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--output', result.stderr)
        self.assertFalse(self.output.exists())
        self.output.write_bytes(b'do not overwrite')
        self.assertNotEqual(self.build().returncode, 0)
        self.assertEqual(self.output.read_bytes(), b'do not overwrite')

    def test_source_drift_fails_before_output(self):
        for relative, old, new, error in [
            (PROFILE, b'starship\n', b'wezterm\n', 'expected common, starship, tmux'),
            ('packages/tmux/.tmux.conf', b'source-file -q ~/.tmux/platform.conf\n', b'', 'source drift'),
            (f'{NATIVE_TMUX}/modules/00-core.conf', b'source-file ~/.tmux.conf', b'source-file /other', 'source drift'),
            (f'{NATIVE_TMUX}/modules/00-core.conf', b'allow-passthrough on', b'allow-passthrough off', 'source drift'),
            (f'{NATIVE_TMUX}/modules/60-theme.conf', b'source-file ~/.tmux/themes/', b'', 'source drift'),
            (f'{NATIVE_TMUX}/{THEME}/styles.tmux', b'if-shell ', b'if-shell -b ', 'native palette guard'),
            (f'{NATIVE_TMUX}/modules/10-keys.conf', b'# KEYS\n', b'source-file /other\n', 'source drift'),
            (f'{NATIVE_TMUX}/{THEME}/colors.tmux', b'# kolor', b'source-file ~/.tmux/themes/'
             b'vscode-dark-modern/styles.tmux\n# kolor', 'repeated command'),
            (f'{COLOR_SOURCE}/active', b'vscode-dark-modern', b'../escape', 'expected one basename'),
        ]:
            with self.subTest(relative=relative):
                path = self.checkout / relative
                original = path.read_bytes()
                path.write_bytes(original.replace(old, new))
                try:
                    result = self.build()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(relative, result.stderr)
                    self.assertIn(error, result.stderr)
                    self.assertFalse(self.output.exists())
                finally:
                    path.write_bytes(original)

    @unittest.skipUnless(os.name == 'posix', 'POSIX file types required')
    def test_rejects_symlink_leaves_symlink_parents_and_special_files(self):
        for relative, make_link, error in [
            ('packages/starship/.config/starship.toml', True, 'expected a regular source file'),
            (f'{COLOR_SOURCE}/vscode-dark-modern.toml', True, 'expected a regular source file'),
            ('packages/tmux/.tmux/modules', True, 'source parent must be a directory'),
            (f'{COLOR_SOURCE}/active', False, 'expected a regular source file'),
        ]:
            with self.subTest(relative=relative):
                path = self.checkout / relative
                moved = self.work / 'untrusted-target'
                path.rename(moved)
                try:
                    if make_link:
                        path.symlink_to(moved)
                    else:
                        os.mkfifo(path)
                    result = self.build()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(relative, result.stderr)
                    self.assertIn(error, result.stderr)
                    self.assertFalse(self.output.exists())
                finally:
                    path.unlink(missing_ok=True)
                    moved.rename(path)

    def test_native_deploy_cli_does_not_consume_build_only_profile(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/dotfiles/core/deploy.py'),
                                 'install', '--profile', 'linux-remote', '--dry-run'],
                                cwd=self.work, env=self.env, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("choose from 'mac', 'wsl', 'windows'", result.stderr)


if __name__ == '__main__':
    unittest.main()
