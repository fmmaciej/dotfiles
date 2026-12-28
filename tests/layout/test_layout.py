"""Portable package, documentation and ignore contracts."""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('deploy', ROOT / 'scripts/dotfiles/core/deploy.py')
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class LayoutTests(unittest.TestCase):
    def test_profiles_have_valid_packages_and_platform_bases(self):
        for profile in ('linux', 'mac', 'wsl', 'windows'):
            packages = deploy.profile_packages(profile)
            self.assertIn('vim', packages)
            self.assertIn('opencode', packages)
            self.assertNotIn('scripts', packages)

    def test_copy_mode_half_page_keys_reach_psmux(self):
        bindings = (ROOT / 'packages/psmux/.tmux/modules/20-copy-paste.conf').read_text()
        terminal = (ROOT / 'packages/wezterm-windows/.config/wezterm/platform.lua').read_text()
        for key, action in [('PageUp', 'halfpage-up'), ('PageDown', 'halfpage-down')]:
            self.assertIn(f'bind -T copy-mode-vi S-{key} send-keys -X {action}', bindings)
            self.assertIn(f"{{ key = '{key}', mods = 'SHIFT', action = act.DisableDefaultAssignment }}", terminal)

    def test_shared_plugin_and_bootstrap_remain(self):
        self.assertTrue((ROOT / 'packages/vim/.vim/autoload/plug.vim').is_file())
        self.assertFalse((ROOT / 'packages/vim/vimfiles/autoload/plug.vim').exists())
        self.assertTrue((ROOT / 'packages/opencode/.config/opencode/plugins/personal-ui/vendor/LICENSE').is_file())

    def test_local_markdown_links_resolve(self):
        tracked = subprocess.check_output(
            ['git', 'ls-files', '-z', '--', 'README.md', 'docs'], cwd=ROOT, text=True)
        for name in tracked.split('\0'):
            path = ROOT / name
            if path.suffix != '.md':
                continue
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                if '://' not in target and not target.startswith('#'):
                    self.assertTrue((path.parent / target.split('#', 1)[0]).exists(), (path, target))

    def test_local_state_is_ignored_but_sources_are_visible(self):
        for name, ignored in [
            ('.generated/mac/yazi/.config/yazi/yazi.toml', True),
            ('.venv/bin/python', True),
            ('packages/powershell/.config/powershell/proxy.local.psd1', True),
            ('packages/opencode/.config/opencode/node_modules/x/index.js', True),
            ('packages/atuin/.local/share/atuin/history.db', True),
            ('packages/vim/.vim/plugged/x/plugin.vim', True),
            ('packages/opencode/.config/opencode/plugins/personal-ui/vendor/vim.js', False),
            ('packages/vim/.vim/autoload/plug.vim', False),
            ('profiles/mac', False),
        ]:
            result = subprocess.run(['git', 'check-ignore', '--no-index', '--quiet', name], cwd=ROOT)
            self.assertEqual(result.returncode == 0, ignored, name)


if __name__ == '__main__':
    unittest.main()
