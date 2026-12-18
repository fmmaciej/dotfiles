"""Exercise the Linux remote bootstrap with disposable Git origins and HOME."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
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
            'XDG_STATE_HOME': str(self.home / '.local/state'),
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
            **{f'packages/{package}/fixture-{package}': package for package in profile.splitlines()},
            'packages/bash/.bashrc': 'alias fixture=true\n',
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
            'lib/dotfiles-profile.sh': 'remote_ssh_dotfiles_read_checkout() { :; }\n'
            'remote_ssh_dotfiles_core_v1() { :; }\n'
            'remote_ssh_dotfiles_profile_paths_at() {\n'
            '    printf "profiles\\n"\n'
            '    git -C "$1" show "$2:profiles/linux-remote" | sed "s@^@packages/@"\n'
            '}\n'
            'remote_ssh_dotfiles_sparse_safe() { :; }\n'
            'remote_ssh_dotfiles_ignored_safe() { :; }\n',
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

    def runtime_sources(self):
        remote = Path(os.environ['REMOTE_SSH_TEST_RUNTIME'])
        runtime = {name: (remote / name).read_text() for name in [
            'lib/dotfiles-profile.sh', 'shell/config.lib.sh',
            *[f'shell/config/{name}.sh' for name in ('entries', 'path', 'parse', 'markers', 'load')],
        ]}
        runtime['bin/remote-ssh'] = '#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/install.log"\n'
        return runtime

    @unittest.skipUnless(os.environ.get('REMOTE_SSH_TEST_RUNTIME'), 'supply a trusted remote-ssh checkout')
    def test_failed_install_keeps_new_policy_until_configured(self):
        runtime = self.runtime_sources()
        runtime['bin/remote-ssh'] += 'test ! -f "$HOME/fail" || exit 9\n'
        self.origin('remote-ssh-origin', runtime)
        self.origin('dotfiles-origin', {
            'profiles/linux-remote': 'bash',
            **{name: (ROOT / name).read_text() for name in
               ('packages/bash/.bashrc', 'packages/bash/.config/bash/zoxide.bash')},
        })
        pending = self.home / '.local/state/remote-ssh/dotfiles-bootstrap.pending'
        fail = self.home / 'fail'
        fail.touch()
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 9, result.stderr)
        self.assertTrue(pending.is_file())
        self.assertFalse(self.config.exists())
        fail.unlink()
        self.assertEqual(self.bootstrap().returncode, 0)
        self.assertTrue(pending.is_file())
        for policy in ('isolated', 'isolated', 'shared', ''):
            if policy != 'isolated':
                lines = [line for line in self.config.read_text().splitlines()
                         if not line.startswith('REMOTE_SSH_ATUIN_HISTORY=')]
                if policy:
                    lines.append('REMOTE_SSH_ATUIN_HISTORY=' + policy)
                self.config.write_text('\n'.join(lines) + '\n')
            database = self.home / ('.local/share/remote-ssh/atuin/data/history.db'
                                    if policy == 'isolated' else '.local/share/atuin/history.db')
            database.parent.mkdir(parents=True, exist_ok=True)
            database.write_bytes(b'old history')
            result = self.bootstrap('--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(database.read_bytes(), b'old history')
            self.assertFalse(pending.exists())
            text = self.config.read_text()
            self.assertEqual(text.count('REMOTE_SSH_DOTFILES_DIR='), 1)
            self.assertEqual(text.count('REMOTE_SSH_ATUIN_HISTORY='), int(bool(policy)))
            if policy:
                self.assertIn('REMOTE_SSH_ATUIN_HISTORY=' + policy, text.splitlines())

    @unittest.skipUnless(os.environ.get('REMOTE_SSH_TEST_RUNTIME'), 'supply a trusted remote-ssh checkout')
    def test_real_runtime_upgrade_validates_target_before_changing_old_install(self):
        runtime = self.runtime_sources()
        old_parser = ('remote_ssh_dotfiles_read_checkout() { :; }\n'
                      'remote_ssh_dotfiles_profile_paths_at() { return 1; }\n')
        self.origin('remote-ssh-origin', runtime | {'lib/dotfiles-profile.sh': old_parser})
        self.origin('dotfiles-origin', {
            'profiles/linux-remote': 'common\n',
            '.gitignore': '*.local\n',
            'packages/common/.editorconfig': 'root=true\n',
            'packages/windows-only/settings': 'not selected\n',
        })
        share = self.home / '.local/share'
        share.mkdir(parents=True)
        for name in ('remote-ssh', 'dotfiles'):
            origin = self.root / (name + '-origin')
            self.git(origin, 'branch', '-m', 'integration')
            self.env[name.upper().replace('-', '_') + '_BRANCH'] = 'integration'
            self.git(share, 'clone', '-q', self.env[name.upper().replace('-', '_') + '_REPO_URL'], name)
        checkout = share / 'dotfiles'
        runtime_checkout = share / 'remote-ssh'
        runtime_origin = self.root / 'remote-ssh-origin'
        (runtime_origin / 'lib/dotfiles-profile.sh').write_text(runtime['lib/dotfiles-profile.sh'])
        self.git(runtime_origin, '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                 'commit', '-qam', 'Support the Bash profile')
        self.config.parent.mkdir(parents=True)
        self.config.write_text('REMOTE_SSH_WELCOME=0\n')
        origin = self.root / 'dotfiles-origin'

        def publish():
            self.git(origin, 'add', '.')
            self.git(origin, '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                     'commit', '-qm', 'Fixture change')

        initial = self.git(checkout, 'rev-parse', 'HEAD')
        self.assertIn('must select bash', self.bootstrap('--apply').stderr)
        (origin / 'profiles/linux-remote').write_bytes(b'common\nba\0sh\n')
        publish()
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 1)
        self.assertIn('NUL', result.stderr)
        (origin / 'profiles/linux-remote').write_text('common\n\nbash # core')
        core = origin / 'packages/bash/.bashrc'
        core.parent.mkdir()
        current = (ROOT / 'packages/bash/.bashrc').read_text()
        for invalid in (self.git(ROOT, 'show', '9301e73:packages/bash/.bashrc'), '# comment\n',
                        'return 0\n', 'return 7\n', current + 'if then\n'):
            core.write_text(invalid)
            publish()
            self.assertIn('invalid Bash core', self.bootstrap('--apply').stderr)
        core.write_text(current)
        publish()
        self.assertIn('zoxide.bash', self.bootstrap('--apply').stderr)
        self.assertEqual(self.git(checkout, 'rev-parse', 'HEAD'), initial)
        self.assertEqual((runtime_checkout / 'lib/dotfiles-profile.sh').read_text(), old_parser)
        self.assertFalse((self.home / 'install.log').exists())
        self.assertEqual(self.config.read_text(), 'REMOTE_SSH_WELCOME=0\n')
        zoxide = core.parent / '.config/bash/zoxide.bash'
        zoxide.parent.mkdir(parents=True)
        zoxide.write_text((ROOT / 'packages/bash/.config/bash/zoxide.bash').read_text())
        publish()
        for path, error in (('profiles/untracked', 'local changes'),
                            ('packages/windows-only/private.local', 'ignored local files')):
            local = checkout / path
            local.write_text('keep\n')
            result = self.bootstrap('--apply')
            self.assertEqual(result.returncode, 1)
            self.assertIn(error, result.stderr)
            self.assertEqual(local.read_text(), 'keep\n')
            self.assertEqual(self.git(checkout, 'rev-parse', 'HEAD'), initial)
            self.assertEqual((runtime_checkout / 'lib/dotfiles-profile.sh').read_text(), old_parser)
            self.assertFalse((self.home / 'install.log').exists())
            local.unlink()
        for _ in range(2):
            result = self.bootstrap('--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((checkout / 'packages/bash/.bashrc').is_file())
        self.assertEqual(self.git(runtime_checkout, 'rev-parse', 'HEAD'),
                         self.git(runtime_origin, 'rev-parse', 'HEAD'))
        self.assertFalse((checkout / 'packages/windows-only').exists())
        self.assertEqual(self.config.read_text().count('REMOTE_SSH_DOTFILES_DIR='), 1)
        self.assertNotIn('REMOTE_SSH_ATUIN_HISTORY', self.config.read_text())
        self.git(checkout, '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                 'commit', '--allow-empty', '-qm', 'Local work')
        before = self.git(checkout, 'rev-parse', 'HEAD')
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 1)
        self.assertIn('cannot be fast-forwarded', result.stderr)
        self.assertEqual(self.git(checkout, 'rev-parse', 'HEAD'), before)
        self.assertEqual(len((self.home / 'install.log').read_text().splitlines()), 2)

    @unittest.skipUnless(os.environ.get('REMOTE_SSH_TEST_RUNTIME'), 'supply a trusted remote-ssh checkout')
    def test_configured_second_checkout_blocks_migration_before_runtime_merge(self):
        remote = Path(os.environ['REMOTE_SSH_TEST_RUNTIME'])
        self.env['GIT_ALLOW_PROTOCOL'] = 'file'
        share = self.home / '.local/share'
        share.mkdir(parents=True)
        runtime = share / 'remote-ssh'
        default = share / 'dotfiles'
        other = self.home / 'custom dotfiles'
        runtime_origin = self.root / 'remote-ssh-origin'
        dots_origin = self.root / 'dotfiles-origin'

        def old_sources(repo, revision, paths):
            archive = subprocess.check_output(
                ['git', '-C', repo, 'archive', revision, '--', *paths], env=self.env)
            with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                return {item.name: files.extractfile(item).read().decode()
                        for item in files if item.isfile()}

        # Exercise the actual old startup and parser. Only the tool installer
        # is a recorder, so even an accidental invocation cannot download tools.
        old = old_sources(remote, 'a684625', ['shell', 'lib'])
        old['bin/remote-ssh'] = self.runtime_sources()['bin/remote-ssh']
        self.origin('remote-ssh-origin', old)
        profile = 'profiles/linux-remote'
        packages = self.git(ROOT, 'show', '9301e73:' + profile).splitlines()
        self.assertNotIn('bash', packages)
        self.origin('dotfiles-origin', old_sources(
            ROOT, '9301e73', [profile, *['packages/' + name for name in packages]]))
        self.git(share, 'clone', '-q', self.env['REMOTE_SSH_REPO_URL'], str(runtime))
        for checkout in (default, other):
            self.git(share, 'clone', '-q', self.env['DOTFILES_REPO_URL'], str(checkout))

        # Advance both origins, leaving all three installed worktrees at the old pair.
        for directory in ('shell', 'lib'):
            (runtime_origin / directory).rename(self.root / ('old-' + directory))
        for name in self.git(remote, 'ls-files', '--', 'shell', 'lib').splitlines():
            if (remote / name).is_file():
                (runtime_origin / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(remote / name, runtime_origin / name)
        shutil.copy2(ROOT / profile, dots_origin / profile)
        for name in (ROOT / profile).read_text().splitlines():
            shutil.copytree(ROOT / 'packages' / name, dots_origin / 'packages' / name,
                            dirs_exist_ok=True)
        for origin in (runtime_origin, dots_origin):
            self.git(origin, 'add', '-A')
            self.git(origin, '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                     'commit', '-qm', 'Compatible upstream')

        self.config.parent.mkdir(parents=True)
        self.config.write_text(f'REMOTE_SSH_DOTFILES_DIR="{other}"\n')
        history = share / 'atuin/history.db'
        history.parent.mkdir()
        history.write_bytes(b'legacy history')
        install_log = self.home / 'install.log'

        def active(checkout):
            env = {key: self.env[key] for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_STATE_HOME')}
            env.update(PATH='/usr/bin:/bin', TERM='dumb', HISTFILE=os.devnull,
                       REMOTE_SSH_UPDATE_CHECK='0', REMOTE_SSH_WELCOME='0',
                       REMOTE_SSH_ENABLE_GIT_SESSION_IDENTITY='0', REMOTE_SSH_ENABLE_ATUIN='0')
            for bash in dict.fromkeys(('/bin/bash', shutil.which('bash'))):
                result = subprocess.run(
                    [bash, '--rcfile', runtime / 'shell/rc.sh', '-ic',
                     '[[ $REMOTE_SSH_DOTFILES_DIR == "$1" ]] && '
                     'remote_ssh_dotfiles_has_package starship && echo ACTIVE', '_', checkout],
                    cwd=self.home, env=env, text=True, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), 'ACTIVE')

        def heads():
            return [self.git(path, 'rev-parse', 'HEAD') for path in (runtime, default, other)]

        def snapshot(include_git=False):
            return {p.relative_to(self.home): (p.stat().st_mode, p.read_bytes())
                    for p in self.home.rglob('*') if (include_git or '.git' not in p.parts)
                    and p.is_file()}

        active(other)
        before = heads()
        preview = snapshot(include_git=True)
        result = self.bootstrap()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(snapshot(include_git=True), preview)
        contents = snapshot()
        result = self.bootstrap('--apply')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f'REMOTE_SSH_DOTFILES_DIR already points to {other}', result.stderr)
        self.assertEqual(heads(), before)
        self.assertEqual(snapshot(), contents)
        self.assertFalse(install_log.exists())
        active(other)

        self.config.write_text(f'REMOTE_SSH_DOTFILES_DIR="{default}"\n')
        for attempt in (1, 2):
            result = self.bootstrap('--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(heads(), [self.git(runtime_origin, 'rev-parse', 'HEAD'),
                                       self.git(dots_origin, 'rev-parse', 'HEAD'), before[2]])
            self.assertEqual(len(install_log.read_text().splitlines()), attempt)
            self.assertEqual(self.config.read_text(), f'REMOTE_SSH_DOTFILES_DIR="{default}"\n')
            self.assertEqual(history.read_bytes(), b'legacy history')
            active(default)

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
