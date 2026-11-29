"""Offline bootstrap tests: real Bash/tar/hash, fake Git/managed tool lifecycle."""

import hashlib
import io
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / 'scripts/dotfiles/build/generate-linux-remote-bootstrap.py'
BASH = os.environ.get('PILOT_TEST_BASH', '/bin/bash')
PIN = '1a23456789abcdef' * 2 + '1a234567'
WRONG_PIN = 'b' * 40
HEADER = 'linux-remote-package.v1'
TOOL_ANCHOR = '.linux-remote-tools-v1'
ARCHIVE_MEMBERS = [
    HEADER, 'config/starship.toml', 'config/tmux/tmux.conf',
    *(f'config/tmux/modules/{name}.conf'
      for name in ('00-core', '10-keys', '20-copy-paste', '30-mouse', '60-theme')),
    *(f'config/tmux/themes/vscode-dark-modern/{name}.tmux'
      for name in ('skel', 'colors', 'styles')),
    'config/tmux/palette.tmux',
]


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='linux-remote-bootstrap-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "home space %s and 'quote'"
        self.tools = self.root / 'fake tools'
        self.source = self.root / "source '$(touch SHOULD-NOT-EXIST)'"
        self.pinned = self.root / 'pinned fixture tree'
        self.blobs = self.root / 'stub blob bytes'
        self.asset = self.root / "config 'with spaces'.tar.gz"
        self.script = self.root / 'bootstrap-linux-remote.sh'
        self.log = self.root / 'calls.log'
        self.r = self.home / '.local/share/linux-remote'
        self.public = self.home / '.local/bin/remote-ssh'
        self.state = self.r / 'state'
        prefix = f'FIXTURE={shlex.quote(str(self.root))}\n'
        self.env = {
            'HOME': str(self.home), 'PATH': f'{self.tools}:/usr/bin:/bin', 'LC_ALL': 'C',
            'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'core.hooksPath',
            'GIT_CONFIG_VALUE_0': str(self.home / 'ignored hooks'),
            'GIT_DIR': str(self.home / 'ignored git dir'),
            'GIT_ASKPASS': str(self.home / 'ignored askpass'),
            'ENV': str(self.home / 'ignored init'),
            'INSTALL_BIN_DIR': str(self.home / 'operator bin'),
            'INSTALL_PREFIX': str(self.home / 'operator opt'),
            'REMOTE_ENV_DIR': str(self.home / 'operator runtime'),
            'XDG_CONFIG_HOME': str(self.home / 'operator xdg'),
            'TMPDIR': str(self.home / 'operator tmp'),
            'TAR_OPTIONS': '--force-local --not-a-valid-tar-option',
        }
        for path in (self.home, self.tools, self.source, self.home / '.config',
                     self.pinned, self.pinned / 'bin', self.pinned / 'lib', self.blobs):
            path.mkdir()
        for path in (self.home / '.bashrc', self.home / '.profile', self.home / '.gitconfig',
                     self.home / '.curlrc', self.home / '.tmux.conf',
                     self.home / '.config/starship.toml'):
            path.write_text('operator-owned sentinel\n')
        self.source.joinpath('abi').write_text('linux-remote-v1\n')
        shutil.copyfile(self.source / 'abi', self.pinned / 'linux-remote-abi.txt')
        (self.pinned / "lib/name with spaces\tand newline\n").write_bytes(b'\0fixture payload\r\n')
        self.source.joinpath('fetch-head').write_text(PIN + '\n')
        self.root.joinpath('fetched-type').write_text('commit\n')
        self.write_executable(self.pinned / 'bin/remote-ssh', prefix + r'''
printf 'runtime %s\n' "$*" >>"$FIXTURE/calls.log"
root="${INSTALL_PREFIX%/*}"
[[ "$root" == "$HOME/.local/share/linux-remote" &&
   "$INSTALL_BIN_DIR" == "$root/bin" && "$INSTALL_PREFIX" == "$root/opt" &&
   "$PATH" == "$INSTALL_BIN_DIR:"* && -f "$root/state/install.v1" && ! -L "$root/state/install.v1" &&
   "$TMPDIR" == "$root/state/tool-env/tmp" &&
   "$XDG_CONFIG_HOME" == "$root/state/tool-env/config" &&
   "$CURL_HOME" == "$root/state/tool-env/home" && -f "$CURL_HOME/.curlrc" &&
   "${GIT_CONFIG_GLOBAL-}" == /dev/null && "${GIT_CONFIG_NOSYSTEM-}" == 1 &&
   -z "${GIT_DIR-}${GIT_CONFIG_COUNT-}${REMOTE_ENV_DIR-}" ]] || {
  # Normal explicit launcher smoke test is intentionally outside bootstrap's env.
  if [[ "$*" == shell ]]; then printf 'fixture entered\n'; exit 0; fi
  printf 'fixture: unsafe or incorrect runtime environment\n' >&2; exit 80
}
case "$*" in
  'install --yes starship')
    [[ ! -e "$root/state/ready.v1" && ! -e "$HOME/.local/bin/remote-ssh" ]] || exit 81
    cmp -s "$root/state/install.v1" "$FIXTURE/expected-install" || exit 82
    [[ -f "$root/config/starship.toml" && ! -e "$root/config/linux-remote-package.v1" ]] || exit 83
    if [[ -f "$FIXTURE/fail-install" ]]; then
      printf 'fixture: no matching pinned Starship asset\n' >&2; exit 1
    fi
    mkdir -p "$INSTALL_PREFIX/starship-fixture" || exit 84
    printf '#!/bin/sh\nexit 0\n' >"$INSTALL_PREFIX/starship-fixture/starship" || exit 84
    chmod +x "$INSTALL_PREFIX/starship-fixture/starship" || exit 84
    if [[ ! -L "$INSTALL_BIN_DIR/starship" ]]; then
      ln -s "$INSTALL_PREFIX/starship-fixture/starship" "$INSTALL_BIN_DIR/" || exit 85
    fi
    if [[ ! -L "$INSTALL_BIN_DIR/remote-ssh" ]]; then
      ln -s "$root/runtime/bin/remote-ssh" "$INSTALL_BIN_DIR/" || exit 85
    fi
    printf 'saved\n' >"$INSTALL_PREFIX/.fixture-journal" || exit 85 ;;
  *) exit 87 ;;
esac
''')
        (self.pinned / 'lib/proof-dependency.sh').write_text(
            'fixture_tool_proof_context() { [ "$LC_ALL" = C ]; }\n')
        (self.pinned / 'lib/linux-remote.sh').write_text(prefix + r'''
printf 'proof source\n' >>"$FIXTURE/calls.log"
remote_ssh_pilot_readonly_tools() {
  local repo="$1" mode="$2" root opt target journal digest
  root="${repo%/*}"; opt="$root/opt"; target="$opt/starship-fixture/starship"
  [[ "$repo" == "$HOME/.local/share/linux-remote/runtime" &&
     -z "${GIT_DIR-}${GIT_CONFIG_COUNT-}${BASH_ENV-}${ENV-}${INSTALL_PREFIX-}${XDG_CONFIG_HOME-}" &&
     "$PATH" != *"$root/"* ]] || return 51
  . "$repo/lib/proof-dependency.sh" && fixture_tool_proof_context || return 52
  printf 'proof %s\n' "$mode" >>"$FIXTURE/calls.log"
  journal=''
  if [[ -f "$opt/.fixture-journal" ]]; then journal="$(cat "$opt/.fixture-journal")"; fi
  case "$mode" in
    admit)
      if [[ -f "$FIXTURE/noisy-admit" ]]; then printf '\0'; fi
      if [[ "$journal" == partial || "$journal" == saved ]]; then return 0; fi
      [[ ! -e "$opt/starship-fixture" && ! -e "$root/bin/starship" &&
         ! -L "$root/bin/starship" ]] ;;
    ready)
      [[ "$journal" == saved && ! -e "$FIXTURE/check-unmanaged" &&
         -L "$root/bin/starship" && "$(readlink "$root/bin/starship")" == "$target" &&
         -f "$target" && -x "$target" ]] || return 53
      if command -v sha256sum >/dev/null; then digest="$(sha256sum <"$target")" || return 54
      else digest="$(shasum -a 256 <"$target")" || return 54; fi
      digest="${digest%% *}"
      if [[ -f "$root/state/starship.v1" ]] &&
         ! printf '%s\n' "$digest" | cmp -s "$root/state/starship.v1" -; then
        printf 'Installed Starship payload differs.\n' >&2
        return 55
      fi
      if [[ -f "$FIXTURE/noncanonical-ready" ]]; then printf '%s\0\n' "$digest"
      else printf '%s\n' "$digest"; fi ;;
    *) return 56 ;;
  esac
}
''')
        tree = bytearray()
        for path in sorted(self.pinned.rglob('*')):
            if path.is_dir():
                metadata = '040000 tree ' + 'd' * 40
            else:
                data = path.read_bytes()
                oid = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
                (self.blobs / oid).write_bytes(data)
                metadata = f'{"100755" if os.access(path, os.X_OK) else "100644"} blob {oid}'
            tree.extend(metadata.encode() + b'\t' + os.fsencode(path.relative_to(self.pinned)) + b'\0')
        (self.root / 'pinned-tree.list').write_bytes(tree)
        self.write_executable(self.tools / 'git', prefix + f'SOURCE={shlex.quote(str(self.source))}\npin={PIN}\n' + r'''
[[ "${GIT_CONFIG_GLOBAL-}" == /dev/null && "${GIT_CONFIG_SYSTEM-}" == /dev/null &&
   "${GIT_CONFIG_NOSYSTEM-}" == 1 && "${GIT_TERMINAL_PROMPT-}" == 0 &&
   "${GIT_ASKPASS-}" == /bin/false && "$HOME" == */state/tool-env/home &&
   "${GIT_OPTIONAL_LOCKS-}" == 0 && "${GIT_NO_REPLACE_OBJECTS-}" == 1 &&
   "${GIT_NO_LAZY_FETCH-}" == 1 && -z "${GIT_DIR-}${GIT_CONFIG_COUNT-}" ]] ||
  { printf 'unsafe Git environment\n' >&2; exit 91; }
options=
while [[ "$1" == -c ]]; do options="$options $2"; shift 2; done
[[ "$options" == *' core.hooksPath=/dev/null '* && "$options" == *' protocol.allow=never '* ]] || exit 92
case "$1" in
  -C)
    [[ "${GIT_ALLOW_PROTOCOL-}" == file:https ]] || exit 93
    repo="$2"; shift 2 ;;
  --git-dir=*)
    repo="${1#--git-dir=}"; repo="${repo%/.git}"
    [[ "$2" == "--work-tree=$repo" && -z "${GIT_ALLOW_PROTOCOL-}" ]] || exit 93
    shift 2 ;;
  *) exit 93 ;;
esac
printf 'git %s\n' "$*" >>"$FIXTURE/calls.log"
case "$*" in
  'init --quiet --template=')
    mkdir "$repo/.git" && printf '[fake-init]\n' >"$repo/.git/config" ;;
  'fetch --no-tags --no-recurse-submodules --no-auto-gc --depth=1 -- '*)
    [[ "${8-}" == "$pin" && "${7-}" == "$SOURCE" ]] || exit 94
    if [[ -f "$FIXTURE/wait-for-fetch" ]]; then
      : >"$FIXTURE/fetch-waiting"
      for ((i=0; i<200; i++)); do
        if [[ -f "$FIXTURE/release-fetch" ]]; then break; fi
        sleep .05
      done
      [[ -f "$FIXTURE/release-fetch" ]] || exit 95
    fi
    cp "$SOURCE/fetch-head" "$repo/.git/FETCH_HEAD" ;;
  'rev-parse --verify FETCH_HEAD') cat "$repo/.git/FETCH_HEAD" ;;
  'rev-parse --show-toplevel') printf '%s\n' "$repo" ;;
  'rev-parse --verify HEAD') cat "$repo/.git/HEAD" ;;
  "cat-file -t $pin") cat "$FIXTURE/fetched-type" ;;
  "show $pin:linux-remote-abi.txt") cat "$SOURCE/abi" ;;
  "checkout --quiet --detach $pin")
    cp -Rp "$FIXTURE/pinned fixture tree/." "$repo/" &&
      printf '%s\n' "$pin" >"$repo/.git/HEAD" ;;
  "fsck --strict --full --no-reflogs --no-dangling --no-progress $pin")
    [[ ! -e "$FIXTURE/corrupt-object" ]] ;;
  "ls-tree -r -t -z --full-tree $pin") cat "$FIXTURE/pinned-tree.list" ;;
  'cat-file blob '*) cat "$FIXTURE/stub blob bytes/$3" ;;
  "diff --cached --quiet $pin --") ;;
  'status --porcelain --untracked-files=all --ignored') ;;  # Deliberately reports clean.
  *) exit 96 ;;
esac
''')
        for command in ('gzip', 'tar', 'mv', 'ln', 'mkdir'):
            real = shutil.which(command, path='/usr/bin:/bin')
            self.assertIsNotNone(real)
            extras = {
                'gzip': r'''
printf 'gzip %s\n' "$1" >>"$FIXTURE/calls.log"
''',
                'tar': r'''
printf 'tar %s\n' "$1" >>"$FIXTURE/calls.log"
case "$1" in -tzf|-tvzf|-xOzf) ;; *) exit 97 ;; esac
''',
                'mv': r'''
if [[ "${3-}" == */runtime && -f "$FIXTURE/interrupt-promotion" ]]; then
  kill -TERM "$PPID"
  exit 1
fi
if [[ "${3-}" == */opt && -f "$FIXTURE/interrupt-tool-promotion" ]]; then
  kill -TERM "$PPID"
  exit 1
fi
''',
                'ln': r'''
if [[ "${1-}" == -s && "${4-}" == */.local/bin/ && -f "$FIXTURE/fail-public" ]]; then
  exit 1
fi
''',
                'mkdir': r'''
if [[ "${2-}" == */state/claim && -f "$FIXTURE/observe-claims" ]]; then
  printf 'claim attempt\n' >>"$FIXTURE/calls.log"
fi
''',
            }[command]
            self.write_executable(self.tools / command, prefix + extras + f'exec {shlex.quote(real)} "$@"\n')
        self.write_executable(self.tools / 'curl', prefix + r'''
printf 'unexpected transport\n' >>"$FIXTURE/calls.log"
exit 98
''')
        self.make_archive()
        self.generate()

    @staticmethod
    def write_executable(path, program):
        path.write_text('#!/bin/bash\n' + program)
        path.chmod(0o700)

    def make_archive(self, entries=None, *, header_pin=PIN, pax=False):
        if entries is None:
            entries = [(name, tarfile.REGTYPE) for name in ARCHIVE_MEMBERS]
        options = {'format': tarfile.PAX_FORMAT, 'pax_headers': {'comment': 'hidden metadata'}} if pax else {
            'format': tarfile.USTAR_FORMAT,
        }
        with tarfile.open(self.asset, 'w:gz', **options) as archive:
            for name, kind in entries:
                item = tarfile.TarInfo(name)
                item.type = kind
                if kind == tarfile.REGTYPE:
                    data = (f'format=1\nruntime_commit={header_pin}\n' if name == HEADER else f'# {name}\n').encode()
                    item.size = len(data)
                    archive.addfile(item, io.BytesIO(data))
                else:
                    if kind in (tarfile.LNKTYPE, tarfile.SYMTYPE):
                        item.linkname = '../outside'
                    archive.addfile(item)

    def generator_command(self, script=None, pin=PIN, digest=None, runtime=None, asset=None):
        digest = digest or hashlib.sha256(self.asset.read_bytes()).hexdigest()
        script = script or self.script
        return [sys.executable, str(GENERATOR), '--runtime-source', str(runtime or self.source),
                '--runtime-commit', pin, '--config-source', str(asset or self.asset),
                '--config-sha256', digest, '--output', str(script)]

    def generate(self, script=None, pin=PIN, digest=None):
        digest = digest or hashlib.sha256(self.asset.read_bytes()).hexdigest()
        self.root.joinpath('expected-install').write_text(
            f'format=1\nruntime_commit={pin}\nconfig_sha256={digest}\n')
        script = script or self.script
        script.unlink(missing_ok=True)
        result = subprocess.run(self.generator_command(script, pin, digest), cwd=self.root,
                                env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return script

    def run_bootstrap(self, *args, code=0, error=None, script=None, env=None):
        result = subprocess.run([BASH, str(script or self.script), *args], cwd=self.root,
                                env=env or self.env, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr + '\n' + self.calls())
        if error:
            self.assertIn(error, result.stderr)
        return result

    def calls(self):
        return self.log.read_text() if self.log.exists() else ''

    @staticmethod
    def snapshot(parent):
        results = {}
        for entry in parent.rglob('*'):
            mode = entry.lstat().st_mode
            data = os.readlink(entry) if stat.S_ISLNK(mode) else entry.read_bytes() if entry.is_file() else None
            results[entry.relative_to(parent)] = (mode, data)
        return results

    def assert_unpublished(self):
        self.assertFalse(os.path.lexists(self.public))
        self.assertFalse(os.path.lexists(self.state / 'ready.v1'))

    def assert_refused_unchanged(self, error):
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap(code=1, error=error)
        self.run_bootstrap('--apply', code=1, error=error)
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls(), calls)

    def assert_readonly_refusal(self, error):
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap(code=1, error=error)
        self.run_bootstrap('--apply', code=1, error=error)
        self.assertEqual(self.snapshot(self.home), before)
        extra = self.calls()[len(calls):]
        for operation in ('git fetch ', 'git checkout ', 'runtime install ', 'tar ', 'unexpected transport'):
            self.assertNotIn(operation, extra)
        return extra

    def assert_ready_config_refusal(self, error, *, digest_valid):
        (self.root / 'observe-claims').touch()
        diagnostics = []
        for args in ((), ('--apply',)):
            with self.subTest(args=args):
                before, calls = self.snapshot(self.home), self.calls()
                result = self.run_bootstrap(*args, code=1, error=error)
                self.assertEqual(result.stdout, '')
                self.assertEqual(self.snapshot(self.home), before)
                diagnostics.append(result.stderr)
                extra = self.calls()[len(calls):]
                for operation in ('git fetch ', 'git checkout ', 'runtime install ', 'unexpected transport',
                                  'claim attempt'):
                    self.assertNotIn(operation, extra)
                if digest_valid:
                    self.assertIn('gzip -dc\n', extra)
                    self.assertEqual(extra.count('tar -tzf\n'), 1)
                else:
                    self.assertNotIn('gzip ', extra)
                    self.assertNotIn('tar ', extra)
        self.assertEqual(diagnostics, [f'linux-remote bootstrap: {error}\n'] * 2)

    def establish_empty_tool_pair(self):
        fail = self.root / 'fail-install'
        fail.touch()
        self.run_bootstrap('--apply', code=1, error='Managed Starship installation failed')
        fail.unlink()
        self.assert_unpublished()

    def mktemp_diagnostic_stage(self):
        result = subprocess.run(['mktemp', str(self.state / 'update-check.XXXXXXXX')],
                                env=self.env, check=True, capture_output=True, text=True, timeout=10)
        stage = Path(result.stdout.rstrip('\n'))
        self.assertEqual(stage.parent, self.state)
        self.assertRegex(stage.name, r'^update-check\.[A-Za-z0-9]{8}$')
        return stage

    def plant_starship_before_tool_phase(self):
        # Interrupt after the real bootstrap has verified the runtime and
        # recorded its promotion, then complete only that directory rename.
        flag = self.root / 'interrupt-promotion'
        flag.touch()
        self.run_bootstrap('--apply', code=1, error='Apply interrupted (TERM)')
        flag.unlink()
        run = self.state.joinpath('runtime.v1').read_text().rstrip('\n')
        (self.state / 'work' / run / 'runtime').rename(self.r / 'runtime')
        self.assertFalse((self.state / 'tools.v1').exists())
        bin_dir = self.r / 'bin'
        release = self.r / 'opt' / 'starship-1.27.0'
        bin_dir.mkdir()
        release.mkdir(parents=True)
        self.write_executable(release / 'starship', 'printf "planted executable\\n"\n')
        (release / '.remote-ssh-release').write_bytes(
            b'format=1\ntool=starship\nversion=1.27.0\nlayout=binary\nexecutable=starship\n')
        (bin_dir / 'starship').symlink_to(release / 'starship')
        (bin_dir / 'remote-ssh').symlink_to(self.r / 'runtime/bin/remote-ssh')

    def test_preview_arguments_success_and_noop(self):
        before = self.snapshot(self.home)
        result = self.run_bootstrap()
        self.assertIn(PIN, result.stdout)
        self.assertIn(str(self.public), result.stdout)
        self.assertEqual(result.stderr, '')
        for args in (('--help',), ('--apply', 'extra'), ('',), ('--apply\n',)):
            self.run_bootstrap(*args, code=2, error='Usage:')
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls(), '')

        result = self.run_bootstrap('--apply')
        invocation = result.stdout.splitlines()[-1]
        self.assertEqual(shlex.split(invocation), [str(self.public), 'shell'])
        shell = subprocess.run([BASH, '-c', invocation], env=self.env, cwd=self.root,
                               text=True, capture_output=True, timeout=10)
        self.assertEqual((shell.returncode, shell.stdout), (0, 'fixture entered\n'))
        cli = str(self.r / 'runtime/bin/remote-ssh')
        self.assertEqual(os.readlink(self.public), cli)
        self.assertEqual(os.readlink(self.r / 'bin/remote-ssh'), cli)
        self.assertEqual((self.state / 'ready.v1').read_bytes(), (self.state / 'install.v1').read_bytes())
        self.assertEqual((self.r / 'config/starship.toml').read_text(), '# config/starship.toml\n')
        self.assertFalse((self.r / HEADER).exists())
        self.assertFalse((self.r / 'config' / HEADER).exists())
        self.assertFalse((self.root / 'SHOULD-NOT-EXIST').exists())
        after = self.snapshot(self.home)
        self.assertEqual({path: after[path] for path in before}, before)
        self.assertTrue(all(path.parts[0] == '.local' for path in after.keys() - before.keys()))
        for command in ('git fetch ', 'runtime install --yes starship', 'proof admit\n', 'proof ready\n'):
            self.assertIn(command, self.calls())
        self.asset.unlink()
        shutil.rmtree(self.source)
        env = self.env | {'PATH': f'{self.public.parent}:{self.env["PATH"]}'}
        (self.root / 'observe-claims').touch()
        calls = self.calls()
        ready_preview = self.run_bootstrap(env=env)
        self.assertIn('Linux remote pilot (ready)', ready_preview.stdout)
        self.assertEqual(self.snapshot(self.home), after)
        self.assertEqual(self.calls()[len(calls):].count('tar -tzf\n'), 1)
        calls = self.calls()
        result = self.run_bootstrap('--apply', env=env)
        self.assertTrue(result.stdout.endswith('remote-ssh shell\n'))
        self.assertIn('already ready', result.stdout)
        self.assertEqual(self.snapshot(self.home), after)
        self.assertEqual(self.calls()[len(calls):].count('tar -tzf\n'), 1)
        self.assertNotIn('claim attempt', self.calls())
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 1)
        self.assertEqual(self.calls().count('proof ready\n'), 3)
        self.assertNotIn('runtime check starship', self.calls())

    def test_ready_preview_and_apply_refuse_bad_archive_digest_before_decompression(self):
        self.run_bootstrap('--apply')
        package = self.state / 'package.v1.tar.gz'
        package.write_bytes(package.read_bytes() + b'corruption\n')
        self.assert_ready_config_refusal('Config package SHA-256 mismatch.', digest_valid=False)

    def test_ready_preview_and_apply_refuse_palette_changes_with_valid_archive(self):
        self.run_bootstrap('--apply')
        self.assertEqual((self.state / 'package.v1.tar.gz').read_bytes(), self.asset.read_bytes())
        palette = self.r / 'config/tmux/palette.tmux'
        palette.write_text('altered installed palette\n')
        self.assert_ready_config_refusal(f'Config payload differs: {palette}', digest_valid=True)

    def test_ready_config_inventory_refuses_unexpected_paths(self):
        self.run_bootstrap('--apply')
        unexpected = self.r / 'config/tmux/unexpected\nsubtree'
        (unexpected / 'nested').mkdir(parents=True)
        (unexpected / 'nested/unexpected.file').write_bytes(b'unchanged extra content\n')
        self.assert_ready_config_refusal('Unexpected installed config paths.', digest_valid=True)

    def test_actual_cache_stage_survives_preview_and_apply(self):
        self.run_bootstrap('--apply')
        cache = self.state / 'update-check'
        cache.write_bytes(b'status=error\nmessage=No upstream.\n')
        stage = self.mktemp_diagnostic_stage()
        stage.write_bytes(b'abandoned writer stage\n')
        stage_inode = stage.stat().st_ino
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap()
        self.assertIn('proof ready\n', self.calls()[len(calls):])
        self.assertNotIn('runtime install ', self.calls()[len(calls):])
        result = self.run_bootstrap('--apply')
        self.assertIn('already ready', result.stdout)
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(stage.stat().st_ino, stage_inode)
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_cache_entry_refuses_wrong_name_type_and_redirects(self):
        self.run_bootstrap('--apply')
        for name in ('update-check.123', 'update-check.Ab12cd3', 'update-check.Ab12cd345',
                     'update-check.Ab12-d34', 'update-check.Ab12cd3é',
                     'update-check.shadow.Ab12cd34', 'update-checkx.Ab12cd34'):
            with self.subTest(name=name):
                entry = self.state / name
                entry.touch()
                self.assert_refused_unchanged('Unknown private state entry')
                entry.unlink()
        outside = self.root / 'diagnostic redirect target'
        outside.mkdir()
        sentinel = outside / 'sentinel'
        sentinel.write_bytes(b'off-limits\n')
        for name in ('update-check', 'update-check.Ab12cd34'):
            with self.subTest(name=name):
                entry = self.state / name
                entry.mkdir()
                self.assert_refused_unchanged('Not an owned regular file')
                entry.rmdir()
                entry.symlink_to(sentinel)
                self.assert_refused_unchanged('Not an owned regular file')
                entry.unlink()
                entry.symlink_to(outside / 'dangling')
                self.assert_refused_unchanged('Not an owned regular file')
                entry.unlink()
        redirected = outside / 'actual state'
        self.state.rename(redirected)
        self.state.symlink_to(redirected, target_is_directory=True)
        snapshot = self.snapshot(outside)
        self.assert_refused_unchanged('Not a real owned directory')
        self.assertEqual(self.snapshot(outside), snapshot)
        self.assertEqual(sentinel.read_bytes(), b'off-limits\n')

    def test_wrong_revision_and_abi_tripwire(self):
        self.source.joinpath('fetch-head').write_text(WRONG_PIN + '\n')
        self.run_bootstrap('--apply', code=1, error='does not match the pinned commit')
        self.assertNotIn('git checkout ', self.calls())
        self.assertNotIn('runtime install ', self.calls())
        self.assert_unpublished()
        self.source.joinpath('fetch-head').write_text(PIN + '\n')
        self.root.joinpath('fetched-type').write_text('tag\n')
        self.run_bootstrap('--apply', code=1, error='OID is not a commit')
        self.assertNotIn('git checkout ', self.calls())
        self.root.joinpath('fetched-type').write_text('commit\n')
        self.source.joinpath('abi').write_text('linux-remote-v1\n\n')
        self.run_bootstrap('--apply', code=1, error='ABI is missing or incompatible')
        self.assertNotIn('git checkout ', self.calls())
        self.assertNotIn('runtime install ', self.calls())
        self.assert_unpublished()

    def test_bad_digest_before_any_tar_or_fetch(self):
        self.generate(digest='0' * 64)
        self.run_bootstrap('--apply', code=1, error='SHA-256 mismatch')
        self.assertEqual(self.calls(), '')
        self.assert_unpublished()

    def test_wrong_archive_names_types_extensions_and_header(self):
        correct = [(name, tarfile.REGTYPE) for name in ARCHIVE_MEMBERS]
        cases = (
            (correct[:-1], False, PIN, 'member count'),
            (correct + [('extra', tarfile.REGTYPE)], False, PIN, 'member count'),
            (correct[:-1] + [correct[0]], False, PIN, 'member names'),
            (correct[:-1] + [('../escape', tarfile.REGTYPE)], False, PIN, 'member names'),
            (correct[:-1] + [('/escape', tarfile.REGTYPE)], False, PIN, 'member names'),
            (correct[:-1] + [(ARCHIVE_MEMBERS[-1], tarfile.SYMTYPE)], False, PIN, 'USTAR record'),
            (correct[:-1] + [(ARCHIVE_MEMBERS[-1], tarfile.LNKTYPE)], False, PIN, 'USTAR record'),
            (correct[:-1] + [(ARCHIVE_MEMBERS[-1], tarfile.DIRTYPE)], False, PIN, 'USTAR record'),
            (correct, True, PIN, 'USTAR record'),
            (correct, False, WRONG_PIN, 'header does not match'),
        )
        for entries, pax, header_pin, error in cases:
            with self.subTest(entries=entries[-1], error=error):
                self.make_archive(entries, header_pin=header_pin, pax=pax)
                self.generate()
                self.run_bootstrap('--apply', code=1, error=error)
                self.assert_unpublished()
                self.assertFalse((self.r / 'config').exists())
                self.assertNotIn('git fetch', self.calls())
                shutil.rmtree(self.home / '.local')
        self.assertFalse((self.root / 'escape').exists())

    def test_missing_local_asset_and_missing_utility(self):
        self.asset.unlink()
        before = self.snapshot(self.home)
        self.run_bootstrap(code=1, error='Local config package unavailable')
        self.run_bootstrap('--apply', code=1, error='Local config package unavailable')
        self.run_bootstrap('--apply', code=1, error='Missing required utility: bash',
                           env=self.env | {'PATH': str(self.root / 'empty-tools')})
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls(), '')

    def test_runtime_failure_and_managed_membership(self):
        fail = self.root / 'fail-install'
        fail.touch()
        result = self.run_bootstrap('--apply', code=1, error='Managed Starship installation failed')
        self.assertIn('no matching pinned Starship asset', result.stderr)
        self.assertTrue((self.state / 'install.v1').is_file())
        self.assert_unpublished()
        fail.unlink()
        unmanaged = self.root / 'check-unmanaged'
        unmanaged.touch()
        self.run_bootstrap('--apply', code=1, error='Managed Starship readiness proof failed')
        self.assert_unpublished()
        unmanaged.unlink()
        self.run_bootstrap('--apply')
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 3)

    def test_interruption_recovers_after_record_before_runtime_promotion(self):
        flag = self.root / 'interrupt-promotion'
        flag.touch()
        self.run_bootstrap('--apply', code=1, error='Apply interrupted (TERM)')
        self.assertTrue((self.state / 'runtime.v1').is_file())
        self.assertFalse((self.state / 'claim').exists())
        self.assertFalse((self.r / 'runtime').exists())
        self.assert_unpublished()
        flag.unlink()
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap()
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls(), calls)
        self.run_bootstrap('--apply')
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_coherent_planted_release_and_selectors_without_tool_phase(self):
        self.plant_starship_before_tool_phase()
        self.assert_refused_unchanged('Unowned tool destination (no tools.v1)')
        self.assertNotIn('runtime install ', self.calls())
        self.assert_unpublished()

    def test_final_tool_pair_admission_is_readonly_and_rejects_unproved_release(self):
        self.establish_empty_tool_pair()
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap()
        self.assertEqual(self.snapshot(self.home), before)
        self.assertIn('proof admit\n', self.calls()[len(calls):])
        planted = self.r / 'opt/starship-fixture'
        planted.mkdir()
        tripwire = self.root / 'planted tool ran'
        self.write_executable(planted / 'starship', f'touch {shlex.quote(str(tripwire))}\n')
        (self.r / 'bin/starship').symlink_to(planted / 'starship')
        self.assertIn('proof admit\n',
                      self.assert_readonly_refusal('Managed Starship admission refused'))
        self.assertFalse(tripwire.exists())

        # The fixture models the private wire, not T1's real journal parser.
        (self.r / 'opt/.fixture-journal').write_bytes(b'partial\n')
        before, calls = self.snapshot(self.home), self.calls()
        self.run_bootstrap()
        self.assertEqual(self.snapshot(self.home), before)
        self.assertIn('proof admit\n', self.calls()[len(calls):])
        self.run_bootstrap('--apply')
        self.assertTrue(self.public.is_symlink())
        self.assertFalse(tripwire.exists())
        self.assertEqual(self.calls().count('git fetch '), 1)

    def test_private_reader_requires_silent_admission_and_exact_digest_wire(self):
        self.establish_empty_tool_pair()
        noisy = self.root / 'noisy-admit'
        noisy.touch()
        self.assert_readonly_refusal('Managed Starship admission refused')
        noisy.unlink()
        bad_digest = self.root / 'noncanonical-ready'
        bad_digest.touch()
        self.run_bootstrap('--apply', code=1, error='Managed Starship readiness proof failed')
        seal = self.state / 'starship.v1'
        self.assertFalse(seal.exists())
        self.assert_unpublished()
        bad_digest.unlink()
        self.run_bootstrap('--apply')
        executable = self.r / 'opt/starship-fixture/starship'
        self.assertEqual(seal.read_bytes(),
                         hashlib.sha256(executable.read_bytes()).hexdigest().encode() + b'\n')

    def test_pinned_proof_code_bytes_modes_and_object_integrity_gate(self):
        self.establish_empty_tool_pair()
        runtime = self.r / 'runtime'
        tripwire = self.root / 'unverified proof code ran'
        for relative in ('lib/linux-remote.sh', 'lib/proof-dependency.sh', 'linux-remote-abi.txt'):
            with self.subTest(relative=relative):
                path = runtime / relative
                original = path.read_bytes()
                path.write_bytes(f'touch {shlex.quote(str(tripwire))}\n'.encode() + original)
                log = self.assert_readonly_refusal('Pinned runtime file bytes differ')
                self.assertNotIn('proof source', log)
                self.assertFalse(tripwire.exists())
                path.write_bytes(original)
        dep = runtime / 'lib/proof-dependency.sh'
        mode = stat.S_IMODE(dep.stat().st_mode)
        dep.chmod(mode | stat.S_IXUSR)
        self.assertNotIn('proof source',
                         self.assert_readonly_refusal('types or executable modes differ'))
        dep.chmod(mode)
        corrupt = self.root / 'corrupt-object'
        corrupt.touch()
        self.assertNotIn('proof source',
                         self.assert_readonly_refusal('object integrity check failed'))
        corrupt.unlink()
        self.run_bootstrap('--apply')

    def test_final_tool_pair_requires_local_exact_pin_and_contained_git_metadata(self):
        self.establish_empty_tool_pair()
        runtime = self.r / 'runtime'
        metadata = runtime / '.git'
        outside = self.root / 'outside git metadata'
        outside.write_bytes(b'outside sentinel\n')
        for git_path in ('HEAD', 'index'):
            path = metadata / git_path
            original = path.read_bytes() if path.exists() else None
            path.unlink(missing_ok=True)
            path.symlink_to(outside)
            self.assert_refused_unchanged('Redirected or foreign entry in runtime checkout')
            path.unlink()
            if original is not None:
                path.write_bytes(original)
        common = metadata / 'commondir'
        common.write_bytes(os.fsencode(outside.parent) + b'\n')
        self.assert_refused_unchanged('Unexpected runtime Git indirection')
        common.unlink()
        config = metadata / 'config'
        original = config.read_bytes()
        config.write_bytes(original + b'\n[include]\npath = ' + os.fsencode(outside) + b'\n')
        self.assert_refused_unchanged('Unexpected runtime Git configuration')
        config.write_bytes(original)
        head = metadata / 'HEAD'
        head.write_bytes(WRONG_PIN.encode() + b'\n')
        self.assert_refused_unchanged('Runtime HEAD is not the detached pin')
        head.write_bytes(PIN.encode() + b'\n')
        run = (self.state / 'runtime.v1').read_text().rstrip('\n')
        stage = self.state / 'work' / run / 'runtime'
        runtime.rename(stage)
        self.assert_refused_unchanged('lacks a receipted runtime at its final slot')
        stage.rename(runtime)
        self.assertEqual(outside.read_bytes(), b'outside sentinel\n')
        self.run_bootstrap('--apply')

    def test_unreceipted_lone_tool_paths_even_if_empty_or_dangling(self):
        self.state.mkdir(parents=True)
        (self.state / 'install.v1').write_bytes((self.root / 'expected-install').read_bytes())
        for kind in ('bin', 'opt'):
            with self.subTest(kind=kind):
                path = self.r / kind
                path.mkdir()
                self.assert_refused_unchanged('Unowned tool destination (no tools.v1)')
                path.rmdir()
                path.symlink_to(self.root / 'no redirect target')
                self.assert_refused_unchanged('Not a real owned directory')
                path.unlink()
        self.assert_unpublished()

    def test_interrupted_tool_phase_checks_both_dirs_and_resumes_same_inodes(self):
        flag = self.root / 'interrupt-tool-promotion'
        flag.touch()
        self.run_bootstrap('--apply', code=1, error='Apply interrupted (TERM)')
        flag.unlink()
        self.assertFalse((self.state / 'claim').exists())
        self.assert_unpublished()
        self.assertNotIn('runtime ', self.calls())

        receipt = self.state / 'tools.v1'
        data = receipt.read_bytes()
        self.assertEqual(len(data), 161)
        marker = (self.state / 'install.v1').read_bytes()
        self.assertTrue(data.startswith(marker))
        self.assertRegex(data[len(marker):], rb'^run=run\.[A-Za-z0-9]{8}\n\Z')
        run = self.state / 'work' / data[len(marker) + len(b'run='):-1].decode('ascii')
        self.assertTrue(receipt.samefile(run / 'tools.v1'))
        bin_dir, opt_dir = self.r / 'bin', run / 'opt'
        for kind, path in (('bin', bin_dir), ('opt', opt_dir)):
            self.assertEqual({p.name for p in path.iterdir()}, {TOOL_ANCHOR})
            self.assertEqual((path / TOOL_ANCHOR).read_bytes(), f'kind={kind}\n'.encode())
            self.assertTrue((path / TOOL_ANCHOR).samefile(run / f'{kind}.owner'))
        self.assertFalse((self.r / 'opt').exists())
        self.assertFalse((run / 'bin').exists())
        bin_inode, opt_inode = bin_dir.stat().st_ino, opt_dir.stat().st_ino

        for corrupted in (data + b'\n', data[:-1], data[:8] + b'\x00' + data[8:],
                          data.replace(PIN.encode(), WRONG_PIN.encode(), 1),
                          marker + b'run=run.Bad-Sfx0\n'):
            with self.subTest(corrupted=corrupted):
                receipt.write_bytes(corrupted)
                self.assert_refused_unchanged('Unknown tool phase receipt')
        receipt.write_bytes(data)

        for path in (bin_dir, opt_dir):
            extra = path / '.unexplained'
            extra.touch()
            self.assert_refused_unchanged('Unexpected entries before the tool pair is final')
            extra.unlink()
        for name in ('ready.v1', 'starship.v1'):
            premature = self.state / name
            premature.write_bytes(marker if name == 'ready.v1' else b'0' * 64 + b'\n')
            self.assert_refused_unchanged('Tool verification or readiness before the tool pair is final')
            premature.unlink()
        final_opt = self.r / 'opt'
        final_opt.mkdir()
        self.assert_refused_unchanged('Conflicting staged and final tool opt paths')
        final_opt.rmdir()
        unreceipted = self.state / 'work/run.Abandon1'
        unreceipted.mkdir()
        unrelated = unreceipted / 'unexplained'
        unrelated.write_text('leave me alone\n')
        before = self.snapshot(self.home)
        calls = self.calls()
        self.run_bootstrap()
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls(), calls)
        self.run_bootstrap('--apply')
        self.assertEqual(bin_dir.stat().st_ino, bin_inode)
        self.assertEqual(final_opt.stat().st_ino, opt_inode)
        self.assertTrue((final_opt / TOOL_ANCHOR).samefile(run / 'opt.owner'))
        self.assertEqual(unrelated.read_text(), 'leave me alone\n')
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_ready_tool_directory_or_proof_replacement_refuses_reuse(self):
        self.run_bootstrap('--apply')
        bin_dir = self.r / 'bin'
        held = self.root / 'held original bin'
        bin_dir.rename(held)
        bin_dir.mkdir()
        (bin_dir / TOOL_ANCHOR).write_bytes((held / TOOL_ANCHOR).read_bytes())
        self.assert_refused_unchanged('Tool bin ownership proof does not match')
        (bin_dir / TOOL_ANCHOR).unlink()
        bin_dir.rmdir()
        held.rename(bin_dir)

        run = (self.state / 'tools.v1').read_text().splitlines()[-1].removeprefix('run=')
        proof = self.state / 'work' / run / 'opt.owner'
        original = self.root / 'held original opt proof'
        proof.rename(original)
        clone = self.root / 'other inode with the same anchor bytes'
        clone.write_bytes(original.read_bytes())
        os.link(clone, proof)
        self.assert_refused_unchanged('Tool opt ownership proof does not match')
        proof.unlink()
        original.rename(proof)
        self.run_bootstrap('--apply')
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_claim_blocks_second_cooperating_apply(self):
        (self.root / 'wait-for-fetch').touch()
        with subprocess.Popen([BASH, str(self.script), '--apply'], cwd=self.root, env=self.env,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as first:
            try:
                deadline = time.monotonic() + 5
                while not (self.root / 'fetch-waiting').exists() and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue((self.root / 'fetch-waiting').exists())
                self.assertTrue((self.state / 'claim').is_dir())
                self.run_bootstrap('--apply', code=1, error='An apply claim already exists')
                self.assert_unpublished()
            finally:
                (self.root / 'release-fetch').touch()
            stdout, stderr = first.communicate(timeout=15)
            self.assertEqual(first.returncode, 0, stdout + stderr)
        self.assertFalse((self.state / 'claim').exists())
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_ready_but_unpublished_and_existing_ready_tamper_refusal(self):
        flag = self.root / 'fail-public'
        flag.touch()
        self.run_bootstrap('--apply', code=1, error='Cannot publish launcher without replacement')
        self.assertFalse(os.path.lexists(self.public))
        self.assertTrue((self.state / 'ready.v1').is_file())
        flag.unlink()
        package = self.state / 'package.v1.tar.gz'
        original_package = package.read_bytes()
        package.write_bytes(original_package + b'corruption\n')
        self.assert_ready_config_refusal('Config package SHA-256 mismatch.', digest_valid=False)
        self.assertFalse(os.path.lexists(self.public))
        package.write_bytes(original_package)
        prior = self.snapshot(self.home)
        self.run_bootstrap()
        self.assertEqual(self.snapshot(self.home), prior)
        self.assertFalse(os.path.lexists(self.public))
        self.run_bootstrap('--apply')
        valid = self.public.readlink()
        self.assertEqual(self.calls().count('git fetch '), 1)
        self.assertEqual(self.calls().count('runtime install '), 1)
        tool = self.r / 'opt/starship-fixture/starship'
        original = tool.read_bytes()
        tool.write_bytes(b'tampered')
        self.run_bootstrap('--apply', code=1, error='Installed Starship payload differs')
        self.assertEqual(self.public.readlink(), valid)
        tool.write_bytes(original)
        dirty = self.r / 'runtime/unexpected live file'
        dirty.touch()
        before = self.calls().count('proof source')
        self.run_bootstrap('--apply', code=1, error='unexpected working-tree paths')
        self.assertEqual(self.calls().count('proof source'), before)
        dirty.unlink()
        self.assertEqual(self.public.readlink(), valid)

    def test_foreign_launchers_file_dangling_link_directory_and_expected_link_without_ready(self):
        self.public.parent.mkdir(parents=True)
        for kind in ('file', 'dangling', 'directory', 'expected-destination'):
            with self.subTest(kind=kind):
                if kind == 'file':
                    self.public.write_text('operator file')
                elif kind == 'directory':
                    self.public.mkdir()
                else:
                    self.public.symlink_to(self.r / 'runtime/bin/remote-ssh' if kind == 'expected-destination'
                                           else self.root / 'missing')
                before = self.snapshot(self.home)
                self.run_bootstrap('--apply', code=1, error='Conflicting public launcher')
                self.assertEqual(self.snapshot(self.home), before)
                if kind == 'directory':
                    self.public.rmdir()
                else:
                    self.public.unlink()

    def test_unknown_unowned_redirected_and_mismatched_state(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'sentinel').write_text('off-limits')
        link = self.home / '.local'
        link.symlink_to(outside, target_is_directory=True)
        self.run_bootstrap('--apply', code=1, error='Not a real owned directory')
        link.unlink()
        link.mkdir()
        self.public.parent.symlink_to(outside, target_is_directory=True)
        self.run_bootstrap('--apply', code=1, error='Not a real owned directory')
        self.public.parent.unlink()
        self.state.mkdir(parents=True)
        self.run_bootstrap('--apply', code=1, error='Unknown private state')
        marker = self.state / 'install.v1'
        marker.write_bytes((self.root / 'expected-install').read_bytes() + b'\n')
        self.run_bootstrap('--apply', code=1, error='Different pins or unknown install.v1')
        marker.write_bytes((self.root / 'expected-install').read_bytes())
        (self.state / 'mystery').touch()
        self.run_bootstrap('--apply', code=1, error='Unknown private state entry')
        (self.state / 'mystery').unlink()
        runtime = self.r / 'runtime'
        (runtime / '.git').mkdir(parents=True)
        (runtime / '.git/HEAD').write_text(PIN + '\n')
        self.run_bootstrap('--apply', code=1, error='Unowned runtime destination')
        self.assertEqual((runtime / '.git/HEAD').read_text(), PIN + '\n')
        shutil.rmtree(runtime)
        (self.r / 'opt').symlink_to(outside, target_is_directory=True)
        self.run_bootstrap('--apply', code=1, error='Not a real owned directory')
        self.assertEqual((outside / 'sentinel').read_text(), 'off-limits')
        self.assertEqual(self.calls(), '')

    @unittest.skipUnless(shutil.which('shasum', path='/usr/bin:/bin'), 'shasum unavailable')
    def test_shasum_fallback(self):
        utilities = self.root / 'base utilities without sha256sum'
        utilities.mkdir()
        for name in ('bash gzip od awk grep sed find date uname mktemp env cat cmp chmod cp '
                     'dirname ls mkdir readlink rm rmdir shasum sort tr').split():
            real = shutil.which(name, path='/usr/bin:/bin')
            self.assertIsNotNone(real, name)
            (utilities / name).symlink_to(real)
        self.run_bootstrap('--apply', env=self.env | {'PATH': f'{self.tools}:{utilities}'})
        self.assertTrue(self.public.is_symlink())

    def test_different_pin_preserves_previous_published_install(self):
        self.run_bootstrap('--apply')
        before = self.snapshot(self.home)
        other = self.generate(self.root / 'other-bootstrap.sh', pin=WRONG_PIN)
        self.run_bootstrap('--apply', script=other, code=1, error='Different pins or unknown install.v1')
        self.assertEqual(self.snapshot(self.home), before)
        self.assertEqual(self.calls().count('runtime install '), 1)

    def test_generator_validates_pins_sources_and_existing_output(self):
        path = self.root / 'no-output.sh'
        for options in ({'pin': 'A' * 40}, {'pin': 'a' * 7}, {'digest': 'B' * 64},
                        {'runtime': 'git@host:repo'}, {'runtime': 'https://name@host/repo'},
                        {'asset': 'https://example.invalid/example?sensitive=value'},
                        {'asset': '/tmp/a\nb'}):
            with self.subTest(options=options):
                result = subprocess.run(self.generator_command(path, **options), env=self.env,
                                        text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(path.exists())
        expect = self.script.read_bytes()
        result = subprocess.run(self.generator_command(), env=self.env, text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.script.read_bytes(), expect)


if __name__ == '__main__':
    unittest.main()
