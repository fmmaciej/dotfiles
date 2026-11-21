#!/usr/bin/env python3
"""Run portable test areas independently so they need no package boilerplate."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
failed = False
for area in ('layout', 'render', 'deployment', 'bash', 'zsh', 'applications'):
    directory = root / 'tests' / area
    if directory.is_dir():
        result = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(directory), '-v'], cwd=root)
        failed |= result.returncode != 0
sys.exit(int(failed))
