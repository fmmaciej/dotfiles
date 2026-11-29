"""AC-006 component evidence: the packaged config on real isolated GNU tmux."""
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
TMUX = shutil.which('tmux')
THEME = 'themes/vscode-dark-modern'
FIXTURE_INPUTS = (
    'tmux.conf', 'palette.tmux', 'modules/00-core.conf', 'modules/10-keys.conf',
    'modules/20-copy-paste.conf', 'modules/30-mouse.conf', 'modules/60-theme.conf',
    f'{THEME}/skel.tmux', f'{THEME}/colors.tmux', f'{THEME}/styles.tmux',
)


def glob_literal(path):
    return re.sub(r'([*?\[\]\\])', r'\\\1', str(path))


def fixture_tmux(action, socket):
    """Component-only stand-in for T1's real startup wrapper and reload helper."""
    env = os.environ
    config = Path(env['FIXTURE_CONFIG'])
    work = Path(env['FIXTURE_WORK'])
    directories = (config.parent.parent, config.parent, config, config / 'modules',
                   config / 'themes', config / THEME)
    for directory in directories:
        require_fixture_input(directory, stat.S_ISDIR, os.R_OK | os.X_OK)
    for relative in FIXTURE_INPUTS:
        require_fixture_input(config / relative, stat.S_ISREG, os.R_OK)
    tmux = env['LINUX_REMOTE_TMUX_BIN']
    os.chdir(work)
    entry = config / 'tmux.conf'
    command = (['-f', str(entry), 'new-session', '-d', '-s', 'pilot'] if action == 'start'
               else ['source-file', glob_literal(entry)])
    os.execv(tmux, [tmux, '-S', socket, *command])


def require_fixture_input(path, type_check, access):
    try:
        info = path.lstat()
    except OSError:
        raise SystemExit(f'fixture tmux input refused: {path}')
    if not type_check(info.st_mode) or info.st_uid != os.getuid() or not os.access(path, access):
        raise SystemExit(f'fixture tmux input refused: {path}')


def reload_via_prefix(socket, work, env):
    # Use actual terminal input rather than send-keys -K (tmux 3.4+).
    import fcntl
    import pty
    import termios

    master, slave = pty.openpty()
    output = bytearray()
    sent = False
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 100, 0, 0))
        with subprocess.Popen([TMUX, '-S', socket, 'attach-session', '-t', 'pilot'],
                              env=env, cwd=work, stdin=slave, stdout=slave, stderr=slave) as client:
            try:
                deadline = time.monotonic() + 5
                while client.poll() is None and time.monotonic() < deadline:
                    if not select.select([master], [], [], 0.1)[0]:
                        continue
                    output.extend(os.read(master, 65536))
                    # The status line marks that the attached client is ready.
                    if not sent and b' pilot ' in output:
                        os.write(master, b'\x01r')
                        sent = True
                    if b'tmux.conf reloaded' in output or b'tmux.conf reload refused' in output:
                        break
            finally:
                if client.poll() is None:
                    client.terminate()
                    try:
                        client.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        client.kill()
    finally:
        os.close(slave)
        os.close(master)
    return bytes(output)


@unittest.skipUnless(os.name == 'posix' and TMUX, 'GNU tmux required')
class LinuxRemoteTmuxTests(unittest.TestCase):
    def test_packaged_startup_reload_theme_and_panes_do_not_use_ordinary_home(self):
        with tempfile.TemporaryDirectory(prefix='df-pilot-tmux-') as temporary:
            work = Path(temporary).resolve()
            home = work / r'''ordinary [pilot]*?\literal ' "$literal";'''
            root = home / '.local/share/linux-remote'
            runtime = root / 'runtime'
            launcher = work / 'stable launcher [*?] "$literal"'
            helper = runtime / '''nested [*?] ' "$literal"/reload helper [*?] "$literal"'''
            launches = home / 'launches'
            archive_path = work / 'linux-remote-config.tar.gz'
            env = {'HOME': str(home), 'PATH': os.environ['PATH'], 'TERM': 'xterm-256color',
                   'SHELL': '/bin/bash', 'XDG_CONFIG_HOME': str(home / '.config'),
                   'FIXTURE_NORMAL_MODULE': glob_literal(home / '.tmux/modules/00-core.conf'),
                   'FIXTURE_NORMAL_PALETTE': glob_literal(home / '.config/dotfiles/colors.tmux')}

            ordinary_config = home / '.tmux.conf'
            ordinary_inputs = {
                ordinary_config: 'set -g prefix C-b\nset -g @ordinary config\n'
                                 'source-file "${FIXTURE_NORMAL_MODULE}"\n'
                                 'source-file "${FIXTURE_NORMAL_PALETTE}"\n',
                home / '.tmux/modules/00-core.conf': 'set -g @ordinary_module module\n',
                home / '.tmux/platform.conf': 'set -g @ordinary_platform platform\n',
                home / '.tmux' / THEME / 'styles.tmux': 'set -g @ordinary_theme theme\n',
                home / '.config/tmux/tmux.conf': 'set -g @ordinary_xdg xdg\n',
                home / '.config/dotfiles/colors.tmux': 'set -g @accent "#000001"\n',
            }
            for path, data in ordinary_inputs.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(data)
            launcher.write_text('#!/bin/sh\nprintf "%s:%s\\n" "$#" "$1" >> "$HOME/launches"\n'
                                'exec /bin/sleep 60\n')
            launcher.chmod(0o700)
            helper.parent.mkdir(parents=True)
            helper.write_text('#!/bin/sh\nexec "$FIXTURE_PYTHON" -I -B "$FIXTURE_SCRIPT" '
                              '--fixture-tmux reload "$FIXTURE_SOCKET"\n')
            helper.chmod(0o700)
            subprocess.run([sys.executable, str(ROOT / 'scripts/dotfiles/build/build-linux-remote.py'),
                            '--runtime-commit', '0123456789abcdef0123456789abcdef01234567',
                            '--output', str(archive_path)], cwd=work, env=env, check=True, timeout=10)
            # Extract only the archive produced in this test, never external data.
            with tarfile.open(archive_path, 'r:gz') as archive:
                for member in archive.getmembers():
                    path = root / member.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.extractfile(member).read())
            config_dir = root / 'config/tmux'
            # This path matches the unescaped glob, not the literal directory.
            decoy = (work / '''ordinary p-decoyliteral ' "$literal";''' /
                     '.local/share/linux-remote/config/tmux/modules/00-core.conf')
            decoy.parent.mkdir(parents=True)
            decoy.write_text('set -g @glob_decoy found\n')
            # The fixture has a private cwd. Relative -S avoids sockaddr_un
            # length limits without using sockets outside that directory.
            unique = uuid.uuid4().hex
            normal = f'./ordinary-{unique}'
            pilot = f'./pilot-{unique}'
            rejected = f'./rejected-{unique}'
            pilot_env = env | {
                'LINUX_REMOTE_TMUX_CONFIG_GLOB': glob_literal(config_dir),
                'LINUX_REMOTE_TMUX_RELOAD': str(helper),
                'LINUX_REMOTE_TMUX_BIN': TMUX,
                'LINUX_REMOTE_LAUNCHER': str(launcher),
                'FIXTURE_CONFIG': str(config_dir),
                'FIXTURE_WORK': str(work),
                'FIXTURE_SOCKET': pilot,
                'FIXTURE_PYTHON': sys.executable,
                'FIXTURE_SCRIPT': str(Path(__file__).resolve()),
            }

            def start_pilot(socket):
                return subprocess.run([sys.executable, '-I', '-B', pilot_env['FIXTURE_SCRIPT'],
                                       '--fixture-tmux', 'start', socket],
                                      env=pilot_env, cwd=work, capture_output=True, text=True, timeout=10)

            def call(socket, *args):
                result = subprocess.run([TMUX, '-S', socket, *args], env=env, cwd=work,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, (args, result.stdout, result.stderr))
                return result.stdout.strip()

            def value(socket, option):
                return call(socket, 'show-options', '-gv', option)

            def check_pilot_settings():
                self.assertEqual(value(pilot, 'prefix'), 'C-a')
                self.assertEqual(value(pilot, 'default-shell'), '/bin/sh')
                self.assertEqual(value(pilot, 'default-command'), 'exec "$LINUX_REMOTE_LAUNCHER" shell')
                self.assertEqual(value(pilot, 'status'), 'on')
                self.assertEqual(value(pilot, 'status-style'), 'fg=#d4d4d4,bg=#1e1e1e')
                self.assertEqual(value(pilot, 'pane-active-border-style'), 'fg=#007acc')
                self.assertEqual(value(pilot, '@accent'), '#007acc')
                options = call(pilot, 'show-options', '-g')
                self.assertNotIn('@ordinary', options)
                self.assertNotIn('@glob_decoy', options)

            def wait_for_launches(count):
                deadline = time.monotonic() + 5
                actual = []
                while time.monotonic() < deadline:
                    if launches.exists():
                        actual = launches.read_text().splitlines()
                        if len(actual) >= count:
                            break
                    time.sleep(0.02)
                self.assertEqual(actual, ['1:shell'] * count)

            try:
                call(normal, '-f', str(ordinary_config), 'new-session', '-d', '-s', 'ordinary', '/bin/sleep 60')
                normal_options = call(normal, 'show-options', '-g')
                self.assertEqual(value(normal, 'prefix'), 'C-b')
                self.assertEqual(value(normal, '@ordinary'), 'config')
                self.assertEqual(value(normal, '@ordinary_module'), 'module')
                self.assertEqual(value(normal, '@accent'), '#000001')

                started = start_pilot(pilot)
                self.assertEqual((started.returncode, started.stdout, started.stderr), (0, '', ''))
                # Configuration errors can be displayed in pane view mode
                # instead of being returned on the starting client's stderr.
                self.assertEqual(call(pilot, 'display-message', '-p', '-t', 'pilot:', '#{pane_in_mode}'), '0')
                check_pilot_settings()
                wait_for_launches(1)
                self.assertIn('split-window -v', call(pilot, 'list-keys', '-T', 'prefix', 'v'))
                self.assertIn('copy-selection-and-cancel', call(pilot, 'list-keys', '-T', 'copy-mode-vi', 'y'))

                # The client deliberately does not supply the pilot variables.
                # Exercise the actual binding, not a literal source-file command.
                call(pilot, 'set-option', '-g', '@accent', '#ffffff')
                call(pilot, 'set-option', '-g', 'status-style', 'default')
                saved = work / 'saved-input'
                for relative, redirect in [
                    ('modules/00-core.conf', home / '.tmux/modules/00-core.conf'),
                    (THEME, home / '.tmux' / THEME),
                    ('palette.tmux', home / '.config/dotfiles/colors.tmux'),
                    ('..', home / '.config'),
                    ('palette.tmux', 'directory'),
                    ('palette.tmux', None),
                ]:
                    with self.subTest(relative=relative, redirect=redirect):
                        path = config_dir.parent if relative == '..' else config_dir / relative
                        path.rename(saved)
                        try:
                            if redirect == 'directory':
                                path.mkdir()
                            elif redirect is not None:
                                path.symlink_to(redirect)
                            failed = start_pilot(rejected)
                            self.assertNotEqual(failed.returncode, 0)
                            self.assertIn('fixture tmux input refused:', failed.stderr)
                            self.assertFalse((work / rejected).exists())
                            reply = reload_via_prefix(pilot, work, env)
                            self.assertIn(b'tmux.conf reload refused', reply)
                            self.assertNotIn(b'tmux.conf reloaded', reply)
                            self.assertEqual(value(pilot, '@accent'), '#ffffff')
                            self.assertEqual(value(pilot, 'status-style'), 'default')
                            self.assertNotIn('@ordinary', call(pilot, 'show-options', '-g'))
                        finally:
                            if path.is_symlink():
                                path.unlink()
                            elif path.is_dir():
                                path.rmdir()
                            saved.rename(path)

                # These redirects could run a different helper before its
                # own validation. Test the packaged pre-exec guard with an
                # independent tripwire, against the already-running server.
                for index, path in enumerate((helper, helper.parent, runtime, root,
                                              root.parent, home / '.local', home)):
                    with self.subTest(redirected_helper_ancestor=path.name):
                        outside = work / f'outside redirect {index}'
                        tripwire = work / f'outside helper ran {index}'
                        if path == helper:
                            malicious = outside
                        else:
                            malicious = outside / helper.relative_to(path)
                            malicious.parent.mkdir(parents=True)
                        malicious.write_text(
                            '#!/bin/sh\n'
                            f'printf "unsafe\\n" > {shlex.quote(str(tripwire))}\n'
                            'cd "$FIXTURE_WORK" || exit 1\n'
                            '"$LINUX_REMOTE_TMUX_BIN" -S "$FIXTURE_SOCKET" set-option -g @accent "#b00000"\n')
                        malicious.chmod(0o700)
                        path.rename(saved)
                        try:
                            path.symlink_to(outside, target_is_directory=path != helper)
                            reply = reload_via_prefix(pilot, work, env)
                            self.assertIn(b'tmux.conf reload refused', reply)
                            self.assertNotIn(b'tmux.conf reloaded', reply)
                            self.assertFalse(tripwire.exists())
                            self.assertEqual(value(pilot, '@accent'), '#ffffff')
                            self.assertEqual(value(pilot, 'status-style'), 'default')
                            self.assertEqual(call(normal, 'show-options', '-g'), normal_options)
                        finally:
                            path.unlink()
                            saved.rename(path)
                reply = reload_via_prefix(pilot, work, env)
                self.assertIn(b'tmux.conf reloaded', reply)
                check_pilot_settings()
                call(pilot, 'split-window', '-d', '-t', 'pilot:')
                wait_for_launches(2)
                self.assertEqual(call(normal, 'list-sessions', '-F', '#{session_name}'), 'ordinary')
                self.assertEqual(call(normal, 'show-options', '-g'), normal_options)
                for path, data in ordinary_inputs.items():
                    self.assertEqual(path.read_text(), data)
            finally:
                for socket in (pilot, normal, rejected):
                    subprocess.run([TMUX, '-S', socket, 'kill-server'], env=env, cwd=work,
                                   capture_output=True, timeout=10)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--fixture-tmux']:
        fixture_tmux(*sys.argv[2:])
    else:
        unittest.main()
