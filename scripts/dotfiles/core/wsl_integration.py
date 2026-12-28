"""Opt-in links from a WSL home to Windows OpenSSH, outside Stow."""
from ipaddress import ip_address
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import socket
import stat
import subprocess


def require_wsl():
    if not (os.environ.get('WSL_DISTRO_NAME') or os.environ.get('WSL_INTEROP')
            or 'microsoft' in os.uname().release.lower()):
        raise ValueError('Run integrate-wsl inside WSL with Windows interop enabled.')


def check_host(name):
    """Compare actual lookups without opening either SSH tree or changing DNS."""
    require_wsl()
    if len(name) > 254 or not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label)
                                  for label in name.removesuffix('.').split('.')):
        raise ValueError('Expected a DNS host name.')
    result = subprocess.run([
        'powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command',
        "$ErrorActionPreference='Stop'; "
        f"[Net.Dns]::GetHostAddresses('{name}') | ForEach-Object {{ $_.IPAddressToString }}",
    ], capture_output=True, text=True, errors='replace')
    windows = {str(ip_address(line.strip())) for line in result.stdout.splitlines()
               if line.strip()} if not result.returncode else set()
    try:
        linux = {str(ip_address(info[4][0])) for info in socket.getaddrinfo(name, None)}
    except socket.gaierror:
        linux = set()
    for label, addresses in [('Windows', windows), ('WSL', linux)]:
        print(f'{label}: {", ".join(sorted(addresses)) or "lookup failed"}')
    if not windows or not linux:
        raise ValueError('Lookup failed. Check Windows interop and WSL 2 DNS tunneling (docs/wsl.md).')
    if windows != linux:
        raise ValueError('Address sets differ. Review local hosts and DNS settings (docs/wsl.md).')
    print('[OK] Address sets match.')


def windows_home():
    profile = subprocess.check_output([
        'powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command',
        '[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); '
        '[Console]::WriteLine($env:USERPROFILE)',
    ], encoding='utf-8').rstrip('\r\n')
    if not PureWindowsPath(profile).is_absolute() or len(profile.splitlines()) != 1:
        raise ValueError('Cannot determine Windows USERPROFILE.')
    translated = subprocess.check_output(['wslpath', '-u', profile], encoding='utf-8').rstrip('\r\n')
    path = Path(translated)
    if not path.is_absolute() or len(translated.splitlines()) != 1 or not path.is_dir():
        raise ValueError('Cannot locate the Windows profile mount.')
    return path.resolve(strict=True)


def check_path(path, directory, private=False):
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode):
        raise ValueError(f'Expected a real {"directory" if directory else "file"}: {path}')
    if private and not directory and stat.S_IMODE(info.st_mode) not in (0o400, 0o600):
        raise ValueError(f'Expected a private file with mode 400 or 600: {path}')
    if (info.st_uid != os.getuid() or info.st_mode & (0o077 if private else 0o022)
            or not os.access(path, os.R_OK | (os.X_OK if directory else 0))):
        raise ValueError(f'Unsafe ownership or permissions: {path}. Check DrvFs metadata and modes.')


def check_tree(path):
    check_path(path, directory=True)
    for child in path.iterdir():
        if stat.S_ISDIR(child.lstat().st_mode):
            check_tree(child)
        else:
            check_path(child, directory=False)


def can_share_directory(source):
    # Treat unknown files as keys. Do not inspect their contents or assume
    # that private keys always start with "id_".
    if source.stat().st_mode & 0o077:
        return False
    for path in source.iterdir():
        if path.name in ('config', 'config.d', 'known_hosts'):
            continue
        # DrvFs usually performs case-insensitive lookups.
        if path.name.casefold() in ('authorized_keys', 'authorized_keys2', 'rc', 'environment'):
            return False
        try:
            check_path(path, directory=False, private=path.suffix != '.pub')
        except ValueError:
            return False
    return True


def ssh_links(source, target, config_only):
    check_path(source, directory=True)
    if target.is_symlink():
        if config_only or not target.exists() or not target.samefile(source):
            raise ValueError(f'Conflicting SSH link: {target}')
    elif target.exists():
        check_path(target, directory=True, private=True)
        config_only = True

    links = {}
    for name in ('config', 'config.d', 'known_hosts'):
        path = source / name
        if not os.path.lexists(path):
            continue
        if name == 'config.d':
            check_tree(path)
        else:
            check_path(path, directory=False)
        links[target / name] = path
    if not config_only:
        if can_share_directory(source):
            return {target: source}
        if target.is_symlink():
            raise ValueError('Existing .ssh link is no longer safe to share. Review permissions and contents.')
        print('Cannot share the entire Windows .ssh directory safely.')
    if not links:
        raise ValueError('No Windows SSH configuration to share.')
    print('Configuration only: use a WSL-accessible SSH agent or local keys.')
    return links


def integrate(home, apply, config_only):
    require_wsl()
    print('Windows integration:')
    if 'wsl2' in os.uname().release.lower():
        print('  [OK]      WSL 2')
    for tool in ('powershell.exe', 'wslpath', 'explorer.exe', 'clip.exe', 'git-credential-manager.exe'):
        print(f'  {"[OK]" if shutil.which(tool) else "[MISSING]":9} {tool}')
    print('  [INFO]    DNS not tested. Use dot wsl --check-host NAME.')
    if not shutil.which('powershell.exe') or not shutil.which('wslpath'):
        raise ValueError('Windows SSH sharing requires powershell.exe and wslpath. Check Windows interop.')
    windows = windows_home()
    home = home.resolve(strict=True)
    if home.is_relative_to(windows) or windows.is_relative_to(home / '.ssh'):
        raise ValueError('Use a separate Linux HOME inside WSL.')
    check_path(home, directory=True)
    print('  [OK]      Windows interop\n\nSSH:')
    source, target = windows / '.ssh', home / '.ssh'
    if not source.is_dir():
        raise ValueError('Missing Windows .ssh directory. Set up Windows OpenSSH first.')
    links = ssh_links(source, target, config_only)
    pending = {}
    for link, path in links.items():
        if link.is_symlink() and link.exists() and link.samefile(path):
            print(f'  [OK]      {link} -> {path}')
        elif os.path.lexists(link):
            raise ValueError(f'Conflict: {link} already exists. Review it before sharing SSH settings.')
        else:
            pending[link] = path
            print(f'  [LINK]    {link} -> {path}')
    if not apply:
        print('Preview only. Use --apply to create missing links.')
    elif target in pending:
        target.symlink_to(source)
    elif pending:
        if not target.exists():
            target.mkdir(mode=0o700)
        # Never write through a directory symlink that appeared after preflight.
        fd = os.open(target, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for link, path in pending.items():
                os.symlink(path, link.name, dir_fd=fd)
        finally:
            os.close(fd)
