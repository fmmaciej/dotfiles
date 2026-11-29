#!/usr/bin/env python3
"""Embed an exact runtime commit and config digest into the pilot bootstrap."""

import argparse
from pathlib import Path
import re
import shlex


def source(value):
    if not value or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise argparse.ArgumentTypeError('source must not contain control characters')
    if value.startswith('/') or re.fullmatch(
        r'https://[A-Za-z0-9.-]+(?::[0-9]+)?(?:/[-A-Za-z0-9._~/%!$&\'()*+,;=:@]*)?',
        value,
    ):
        return value
    raise argparse.ArgumentTypeError('source must be an absolute local path or a public HTTPS URL without credentials, query or fragment')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-source', type=source, required=True)
    parser.add_argument('--runtime-commit', required=True)
    parser.add_argument('--config-source', type=source, required=True)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.runtime_commit):
        parser.error('--runtime-commit must be a full, 40-character lowercase Git OID')
    if not re.fullmatch('[0-9a-f]{64}', args.config_sha256):
        parser.error('--config-sha256 must be a 64-character lowercase SHA-256 digest')

    try:
        template = Path(__file__).with_name('bootstrap-linux-remote.sh.in').read_text(encoding='utf-8')
        marker = '# @@PINNED_INPUTS@@'
        if template.count(marker) != 1:
            raise ValueError('expected exactly one template input marker')
        values = {
            'RUNTIME_SOURCE': args.runtime_source,
            'RUNTIME_COMMIT': args.runtime_commit,
            'CONFIG_SOURCE': args.config_source,
            'CONFIG_SHA256': args.config_sha256,
        }
        assignments = '\n'.join(f'{name}={shlex.quote(value)}' for name, value in values.items())
        # No implicit creation of parent directories or replacement of existing output.
        with args.output.open('x', encoding='utf-8', newline='\n') as output:
            output.write(template.replace(marker, assignments, 1))
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')


if __name__ == '__main__':
    main()
