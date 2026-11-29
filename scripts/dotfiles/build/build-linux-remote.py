#!/usr/bin/env python3
"""Build the data-only linux-remote-config.tar.gz from shared package sources."""
import argparse
import gzip
import io
from pathlib import Path
import re
import runpy
import stat
import tarfile

ROOT = Path(__file__).resolve().parents[3]
PROFILE = 'profiles/linux-remote'
RENDERER = 'scripts/dotfiles/core/render-config.py'
COLORS = 'packages/common/.config/dotfiles/colors'
TMUX = 'config/tmux'
THEME = 'themes/vscode-dark-modern'
MODULES = ('00-core.conf', '10-keys.conf', '20-copy-paste.conf', '30-mouse.conf', '60-theme.conf')

# Member -> editable input. The header comes from --runtime-commit; palette.tmux
# comes from COLORS/active, its selected TOML and the shared RENDERER.
SOURCES = {
    'config/starship.toml': 'packages/starship/.config/starship.toml',
    f'{TMUX}/tmux.conf': 'packages/tmux/.tmux.conf',
    **{
        f'{TMUX}/{name}': f'packages/tmux/.tmux/{name}'
        for name in [*(f'modules/{module}' for module in MODULES),
                     *(f'{THEME}/{part}.tmux' for part in ('skel', 'colors', 'styles'))]
    },
}
INCLUDES = {
    'tmux.conf': tuple(f'modules/{module}' for module in MODULES),
    'modules/60-theme.conf': (f'{THEME}/skel.tmux', f'{THEME}/colors.tmux'),
    f'{THEME}/colors.tmux': (f'{THEME}/styles.tmux',),
}
PLATFORM = b'source-file -q ~/.tmux/platform.conf\n'
RELOAD = b'bind r source-file ~/.tmux.conf \\; display-message "tmux.conf reloaded"\n'
# The fixed shell program treats the raw path only as data. Top-down checks
# stop at a redirected parent before the helper or any outside file can run.
PILOT_RELOAD = (b'bind r if-shell \'p="${LINUX_REMOTE_TMUX_RELOAD-}"; '
                b'case "$p" in /*/.local/share/linux-remote/runtime/*) ;; *) exit 1 ;; esac; '
                b'case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) exit 1 ;; esac; '
                b'd=; rest="${p#/}"; while [ "$rest" != "${rest#*/}" ]; do '
                b'd="$d/${rest%%/*}"; rest="${rest#*/}"; '
                b'[ ! -L "$d" ] && [ -d "$d" ] || exit 1; done; '
                b'[ ! -L "$p" ] && [ -f "$p" ] && [ -x "$p" ] || exit 1; exec "$p"\' '
                b'\'display-message "tmux.conf reloaded"\' '
                b'\'display-message "tmux.conf reload refused"\'\n')
STYLE_GUARD = re.compile(
    rb'(?m)^' + re.escape(b'# Keep the native defaults if shared colors have not been deployed.\n'
                          b'if-shell \'test -r "$HOME/.config/dotfiles/colors.tmux"\' {\n'
                          b'    source-file ~/.config/dotfiles/colors.tmux\n')
    + rb'((?:    (?:set|setw) [^\n]*\n)+)\}\n'
)
NATIVE_PATH = re.compile(rb'\bsource(?:-file)?\b|~/|\$\{?HOME\b')


def regular_source(root, relative):
    """Require ordinary directories and a regular leaf under the checkout."""
    path = root / relative
    for parent in reversed(path.relative_to(root).parents):
        if parent != Path('.') and not stat.S_ISDIR((root / parent).lstat().st_mode):
            raise ValueError(f'{relative}: source parent must be a directory, not a link: {parent}')
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f'{relative}: expected a regular source file, not a link or special file')
    return path


def pilot_source(relative):
    # tmux expands the environment reference when parsing the config. The
    # wrapper supplies an absolute config directory escaped for glob(3).
    return f'source-file "${{LINUX_REMOTE_TMUX_CONFIG_GLOB}}/{relative}"'.encode('ascii')


def rebase_tmux(relative, source, content):
    edits = {
        f'source-file ~/.tmux/{include}\n'.encode('ascii'): pilot_source(include) + b'\n'
        for include in INCLUDES.get(relative, ())
    }
    if relative == 'tmux.conf':
        edits[b'# Platform shell, clipboard and optional plugins, after the shared defaults.\n'] = (
            b'# Enter the pilot through its stable launcher for each new pane.\n')
        edits[PLATFORM] = (b'set -g default-shell /bin/sh\n'
                           b'set -g default-command \'exec "$LINUX_REMOTE_LAUNCHER" shell\'\n')
    elif relative == 'modules/00-core.conf':
        edits[RELOAD] = PILOT_RELOAD
        edits[b'set -g allow-passthrough on\n'] = b'set -gq allow-passthrough on\n'
        edits[b'set -s extended-keys on\n'] = b'set -sq extended-keys on\n'
    elif relative == 'modules/60-theme.conf':
        edits[b"set -as terminal-features 'tmux-256color:RGB'\n"] = (
            b"set -asq terminal-features 'tmux-256color:RGB'\n")
    elif relative == f'{THEME}/styles.tmux':
        # Keep the shared style commands byte-for-byte, including quoting.
        guards = list(STYLE_GUARD.finditer(content))
        if len(guards) != 1:
            raise ValueError(f'{source}: source drift: expected exactly one native palette guard')
        (guard,) = guards
        include = pilot_source('palette.tmux') + b'\n'
        content = content[:guard.start()] + include + guard[1] + content[guard.end():]
        edits[include] = include

    pending = edits.copy()
    lines = []
    for line in content.splitlines(keepends=True):
        if line in pending:
            lines.append(pending.pop(line))
        elif line in edits or (not line.lstrip().startswith(b'#') and NATIVE_PATH.search(line)):
            raise ValueError(f'{source}: source drift: unexpected or repeated command: {line.strip()!r}')
        else:
            lines.append(line)
    if pending:
        raise ValueError(f'{source}: source drift: expected original command: {next(iter(pending)).strip()!r}')
    return b''.join(lines)


def render_palette(root):
    selector = regular_source(root, f'{COLORS}/active')
    names = selector.read_text(encoding='utf-8').splitlines()
    if len(names) != 1 or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', names[0]):
        raise ValueError(f'{COLORS}/active: expected one basename without .toml')
    regular_source(root, f'{COLORS}/{names[0]}.toml')
    # Executing this standalone module via run_path leaves no bytecode in the checkout.
    render_colors = runpy.run_path(str(regular_source(root, RENDERER)))['render_colors']
    return render_colors(selector.parent, {'tmux'})['tmux'].encode('utf-8')


def package_members(root, runtime_commit):
    if not re.fullmatch(r'[0-9a-f]{40}', runtime_commit):
        raise ValueError('--runtime-commit must be 40 lowercase hexadecimal digits')
    if regular_source(root, PROFILE).read_bytes().splitlines() != [b'common', b'starship', b'tmux']:
        raise ValueError(f'{PROFILE}: expected common, starship, tmux in that order')
    members = {'linux-remote-package.v1': f'format=1\nruntime_commit={runtime_commit}\n'.encode('ascii')}
    for member, source in SOURCES.items():
        content = regular_source(root, source).read_bytes()
        if member.startswith(f'{TMUX}/'):
            content = rebase_tmux(member.removeprefix(f'{TMUX}/'), source, content)
        members[member] = content
    members[f'{TMUX}/palette.tmux'] = render_palette(root)
    return members


def write_archive(output, members):
    # No directory records, inferred filesystem metadata, gzip name or timestamp.
    with (
        output.open('xb') as stream,
        gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode='w|', format=tarfile.USTAR_FORMAT) as archive,
    ):
        for name, data in members.items():
            entry = tarfile.TarInfo(name)
            entry.type = tarfile.REGTYPE
            entry.mode = 0o644
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-commit', required=True, metavar='OID')
    parser.add_argument('--output', required=True, type=Path, metavar='FILE',
                        help='create a new archive at FILE (must not exist)')
    args = parser.parse_args()
    try:
        write_archive(args.output, package_members(ROOT, args.runtime_commit))
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')


if __name__ == '__main__':
    main()
