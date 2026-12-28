import json
import os
import subprocess
from pathlib import Path
import plistlib
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
COLOR_SOURCE = ROOT / 'packages/common/.config/dotfiles/colors/vscode-dark-modern.toml'


def nu(expression, **context):
    code = ('use scripts/dotfiles/core/render.nu *; use scripts/dotfiles/core/colors.nu *; '
            'try { ' + expression + ' | to json -r } catch {|err| print -e $err.msg; exit 1 }')
    p = subprocess.run(['nu', '-n', '--no-history', '-c', code], cwd=ROOT, text=True, capture_output=True,
                       env=os.environ | {k: str(v) for k, v in context.items()})
    if p.returncode:
        raise ValueError(p.stderr)
    return json.loads(p.stdout)


def render(paths):
    return nu('render-toml ($env.SOURCES | from json)', SOURCES=json.dumps(list(map(str, paths))))


def colors(directory):
    return nu('render-colors $env.COLOR_DIR --all', COLOR_DIR=directory)


class RendererTests(unittest.TestCase):
    def test_packages_ship_the_selected_palette(self):
        outputs = nu('packaged-colors ($env.PWD | path join packages)')
        self.assertEqual(len(outputs), 11)
        for item in outputs:
            path, expected = Path(item['path']), item['content']
            with self.subTest(path=path):
                self.assertEqual(path.read_text(), expected,
                                 'Run nu -n scripts/dotfiles/core/render.nu --refresh-colors')
        config = tomllib.loads((ROOT / 'packages/starship/.config/starship.toml').read_text())
        self.assertEqual(config['palette'], 'dotfiles')

    def test_shared_colors_are_deterministic_and_reach_every_format(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'active').write_text('custom\n')
            (directory / 'custom.toml').write_text(COLOR_SOURCE.read_text().replace(
                '#007acc', '#123456').replace('#9cdcfe', '#abcdef'))
            (directory / 'unused.toml').write_text('not valid TOML')
            result = colors(directory)
            self.assertEqual(len(result), 13)
            self.assertEqual(result, colors(directory))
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
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / 'active').write_text('custom\n')
            (directory / 'custom.toml').write_text(COLOR_SOURCE.read_text().replace(
                '#b5cea8', '#abcdef').replace('selection_foreground = "#d4d4d4"', 'selection_foreground = "#012345"')
                .replace('#264f78', '#fedcba'))
            output = colors(directory)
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
            result = colors(directory)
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
                    colors(directory)

    def test_color_selector_requires_a_single_existing_set_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            selector = directory / 'active'
            for value in ('', '../colors\n', 'vscode-dark-modern.toml\n', 'first\nsecond\n'):
                with self.subTest(value=value):
                    selector.write_text(value)
                    with self.assertRaisesRegex(ValueError, r'/active: expected one set name'):
                        colors(directory)
            selector.write_text('not-present\n')
            with self.assertRaisesRegex(ValueError, r'not-present\.toml'):
                colors(directory)

    def test_yazi_platforms_use_supported_sorting_and_opener_syntax(self):
        for profile in ('mac', 'wsl', 'windows'):
            relative = '.config/yazi/yazi.toml'
            parsed = tomllib.loads(render([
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
        with tempfile.TemporaryDirectory() as temp:
            base, overlay = (Path(temp) / name for name in ('base.toml', 'overlay.toml'))
            base.write_text('one = {keep=true,change=1}\nlist = [{old=1}, {extra=2}]\n')
            overlay.write_text('one = {change=2}\nlist = [{new=3}]\n')
            result = tomllib.loads(render([base, overlay]))
            self.assertEqual(result, {'one': {'keep': True, 'change': 2}, 'list': [{'new': 3}]})

    def test_all_platform_configs_parse_and_are_deterministic(self):
        for base in ('yazi', 'atuin'):
            relative = f'.config/{base}/{"yazi" if base == "yazi" else "config"}.toml'
            for profile in ('linux', 'mac', 'wsl', 'windows'):
                sources = [ROOT / 'packages' / base / relative]
                overlay = ROOT / 'packages' / f'{base}-{profile}' / relative
                if overlay.is_file():
                    sources.append(overlay)
                first = render(sources)
                self.assertEqual(first, render(sources))
                parsed = tomllib.loads(first)
                self.assertTrue(parsed)
                if base == 'atuin':
                    for key in ('auto_sync', 'update_check', 'enter_accept'):
                        self.assertIs(parsed[key], False)


if __name__ == '__main__':
    unittest.main()
