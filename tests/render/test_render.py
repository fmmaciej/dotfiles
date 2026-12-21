import importlib.util
import json
from pathlib import Path
import plistlib
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('renderer', ROOT / 'scripts/dotfiles/core/render-config.py')
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)
COLOR_SOURCE = ROOT / 'packages/common/.config/dotfiles/colors/vscode-dark-modern.toml'


class RendererTests(unittest.TestCase):
    def test_packages_ship_the_selected_palette(self):
        for path, expected in renderer.packaged_colors(ROOT / 'packages').items():
            with self.subTest(path=path):
                self.assertEqual(path.read_text(), expected,
                                 'Run python3 scripts/dotfiles/core/render-config.py --refresh-colors')
        config = tomllib.loads((ROOT / 'packages/starship/.config/starship.toml').read_text())
        self.assertEqual(config['palette'], 'dotfiles')

    def test_shared_colors_are_deterministic_and_reach_every_format(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'active').write_text('custom\n')
            (directory / 'custom.toml').write_text(COLOR_SOURCE.read_text().replace(
                '#007acc', '#123456').replace('#9cdcfe', '#abcdef'))
            (directory / 'unused.toml').write_text('not valid TOML')
            formats = ('lua', 'tmux', 'json', 'starship', 'skim', 'atuin', 'yazi')
            result = renderer.render_colors(directory, formats)
            self.assertEqual(result, renderer.render_colors(directory, formats))
            self.assertIn('accent = "#123456"', result['lua'])
            self.assertIn('set -g @accent "#123456"', result['tmux'])
            self.assertEqual(json.loads(result['json'])['accent'], '#123456')
            self.assertEqual(json.loads(result['json'])['active_fg'], '#ffffff')
            self.assertEqual(tomllib.loads(result['starship'])['palettes']['dotfiles']['blue'], '#abcdef')
            self.assertIn('prompt:##abcdef', result['skim'])
            self.assertRegex(result['skim'], r'^# [^\n]+\n--color=[^\s]+\n$')
            atuin = tomllib.loads(result['atuin'])
            self.assertEqual(atuin['colors']['Title'], '#abcdef')
            yazi = tomllib.loads(result['yazi'])
            self.assertEqual(yazi['mgr']['cwd']['fg'], '#abcdef')
            self.assertEqual(yazi['mode']['normal_main']['bg'], '#123456')
            self.assertNotIn('filetype', yazi)

    def test_editor_colors_follow_the_same_tokens_and_selection(self):
        colors = tomllib.loads(COLOR_SOURCE.read_text())
        colors['brights'][2] = '#abcdef'
        colors.update(selection_foreground='#012345', selection_background='#fedcba')
        output = renderer.editor_colors(colors, ('flyline', 'psreadline'))
        flyline = dict(line.split('=', 1) for line in output['flyline'].splitlines())
        powershell = json.loads(output['psreadline'])
        self.assertEqual(flyline['recognised-command'], '#abcdef')
        for bash, ps in [('recognised-command', 'Command'), ('unrecognised-command', 'Error'),
                         ('double-quoted-text', 'String'), ('env-var', 'Variable'), ('comment', 'Comment')]:
            self.assertEqual(flyline[bash], powershell[ps])
        self.assertEqual(flyline['selected-text'], '#012345 on #fedcba')
        self.assertEqual(powershell['Selection'], '\x1b[38;2;1;35;69;48;2;254;220;186m')

    def test_vim_bat_and_opencode_share_syntax_colors_with_a_custom_set(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / 'active').write_text('custom\n')
            (directory / 'custom.toml').write_text(COLOR_SOURCE.read_text().replace('#dcdcaa', '#123456'))
            result = renderer.render_colors(directory, ('vim', 'bat', 'eza', 'opencode'))
            self.assertIn('highlight Function guifg=#123456', result['vim'])
            theme = plistlib.loads(result['bat'].encode())
            function, = [rule for rule in theme['settings'] if 'entity.name.function' in rule.get('scope', '')]
            self.assertEqual(function['settings']['foreground'], '#123456')
            opencode = json.loads(result['opencode'])['base']
            self.assertEqual(opencode['syntax']['function'], function['settings']['foreground'])
            self.assertEqual(opencode['background']['selection'], theme['settings'][0]['settings']['selection'])
            self.assertEqual(opencode['text']['feedback']['warning']['base'], '#123456')
            self.assertIn('source: {foreground: "#123456"}', result['eza'])

    def test_shared_colors_reject_invalid_hex_and_wrong_ansi_length(self):
        source = COLOR_SOURCE.read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'active').write_text('custom\n')
            path = directory / 'custom.toml'
            for text, error in [
                (source.replace('#007acc', 'invalid'), 'accent'),
                (source.replace('"#000000", ', ''), 'ansi'),
                (source + 'unknown = "#123456"\n', 'unknown color key'),
                ('invalid = [', 'invalid TOML'),
            ]:
                path.write_text(text)
                with self.assertRaisesRegex(ValueError, error):
                    renderer.render_colors(directory, ('tmux',))

    def test_color_selector_requires_a_single_existing_set_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            selector = directory / 'active'
            for value in ('', '../colors\n', 'vscode-dark-modern.toml\n', 'first\nsecond\n'):
                with self.subTest(value=value):
                    selector.write_text(value)
                    with self.assertRaisesRegex(ValueError, r'/active: expected one set name'):
                        renderer.render_colors(directory, ('tmux',))
            selector.write_text('not-present\n')
            with self.assertRaisesRegex(ValueError, r'not-present\.toml'):
                renderer.render_colors(directory, ('tmux',))

    def test_yazi_platforms_use_supported_sorting_and_opener_syntax(self):
        for profile in ('mac', 'wsl', 'windows'):
            relative = '.config/yazi/yazi.toml'
            parsed = tomllib.loads(renderer.render([
                ROOT / 'packages/yazi' / relative,
                ROOT / f'packages/yazi-{profile}' / relative,
            ]))
            self.assertIs(parsed['mgr']['sort_sensitive'], False)
            self.assertNotIn('case_sensitive', parsed['mgr'])
            if profile == 'mac':
                self.assertEqual(parsed['open']['rules'], [
                    {'mime': 'image/*', 'use': 'preview-pic'},
                    {'mime': 'video/*', 'use': 'preview-vid'},
                ])
            for opener in parsed['opener'].values():
                for command in opener:
                    self.assertNotIn('$0', command['run'])
                    self.assertIn('%s', command['run'])

    def test_recursive_merge_preserves_base_and_replaces_lists(self):
        base = {'one': {'keep': True, 'change': 1}, 'list': [1, 2]}
        result = renderer.merge(base, {'one': {'change': 2}, 'list': [3]})
        self.assertEqual(result, {'one': {'keep': True, 'change': 2}, 'list': [3]})
        self.assertEqual(base['list'], [1, 2])
        self.assertEqual(renderer.merge(result, {'one': {'new': 4}})['one']['change'], 2)

    def test_all_platform_configs_parse_and_are_deterministic(self):
        for base in ('yazi', 'atuin'):
            relative = f'.config/{base}/{"yazi" if base == "yazi" else "config"}.toml'
            for profile in ('mac', 'wsl', 'windows'):
                sources = [ROOT / 'packages' / base / relative]
                overlay = ROOT / 'packages' / f'{base}-{profile}' / relative
                if overlay.is_file():
                    sources.append(overlay)
                first = renderer.render(sources)
                self.assertEqual(first, renderer.render(sources))
                parsed = tomllib.loads(first)
                self.assertTrue(parsed)
                if base == 'atuin':
                    for key in ('auto_sync', 'update_check', 'enter_accept'):
                        self.assertIs(parsed[key], False)


if __name__ == '__main__':
    unittest.main()
