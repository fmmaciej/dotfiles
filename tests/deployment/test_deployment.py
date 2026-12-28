"""Real GNU Stow in disposable checkouts and HOME directories, not live config."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class StowDiagnosticTests(unittest.TestCase):
    def test_plan_comparison_rejects_wrong_sources_missing_and_duplicate_operations(self):
        backend = runpy.run_path(str(ROOT / 'scripts/dotfiles/core/deploy.py'))
        validate = backend['validate_simulation']
        base = Path(__file__).resolve().parent
        group = backend['Group'](base / 'package dir', 'example', base / 'active home', (Path('file'),))
        destination = group.target / 'file'
        normal_link = 'LINK: file => ../package dir/example/file\n'
        footer = 'WARNING: in simulation mode so not modifying filesystem.\n'
        cases = (
            ('install', 'absent', 'LINK: file => ../package dir/example/wrong\n', 'Wrong Stow LINK source'),
            ('install', 'absent', '', 'Missing Stow LINK'),
            ('install', 'absent', normal_link * 2, 'Duplicate Stow LINK'),
            ('uninstall', 'owned', '', 'Missing Stow UNLINK'),
            ('uninstall', 'owned', 'UNLINK: file\nUNLINK: file\n', 'Duplicate Stow UNLINK'),
        )
        for action, state, records, error in cases:
            with self.subTest(action=action, records=records):
                output = subprocess.CompletedProcess(['stow'], 0, b'', (records + footer).encode())
                with patch.dict(validate.__globals__, {'stow': lambda *args, **kwargs: output}):
                    with self.assertRaises(ValueError) as raised:
                        validate(group, group, {destination: state}, action + '-mac')
                    self.assertIn(error, str(raised.exception))
                    self.assertIn(str(destination), str(raised.exception))


@unittest.skipUnless(shutil.which('stow'), 'GNU Stow required')
class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dotfiles-deploy-', dir=os.environ.get('TMPDIR'))
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / 'checkout with spaces'
        self.home = self.root / 'home with spaces'
        self.home.mkdir()
        for name in ('scripts', 'packages', 'profiles'):
            shutil.copytree(ROOT / name, self.repo / name)
        documents = self.root / 'OneDrive [Personal]' / 'Documents'
        self.pwsh = documents / 'PowerShell'
        self.winps = documents / 'WindowsPowerShell'
        self.nu = self.root / 'Nu Data' / 'vendor' / 'autoload'
        init = self.root / 'nu-init.nu'
        init.write_text('# synthetic generated Nu integration\n')
        self.env = os.environ | {
            'HOME': str(self.home), 'DOTFILES_PYTHON': sys.executable,
            'DOTFILES_PWSH_TARGET': str(self.pwsh), 'DOTFILES_WINPS_TARGET': str(self.winps),
            'DOTFILES_NU_AUTOLOAD': str(self.nu), 'DOTFILES_NU_INIT_FILE': str(init),
            'PYTHONDONTWRITEBYTECODE': '1',
        }

    def run_command(self, command='install', profile='mac', *options, success=True, env=None):
        context = (env or self.env).copy()
        if profile == 'windows':
            context['DOTFILES_WINDOWS_ADAPTER'] = 'msys2'
        result = subprocess.run(['bash', str(self.repo / 'scripts/dotfiles.sh'), command,
                                 '--profile', profile, *options], env=context,
                                text=True, capture_output=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_public_unix_rejects_windows_even_with_target_variables(self):
        for action in ('install', 'uninstall', 'check-tools'):
            with self.subTest(action=action):
                result = subprocess.run(
                    [self.repo / 'scripts/dotfiles.sh', action, '--profile', 'windows'],
                    env=self.env, text=True, capture_output=True, timeout=10,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('--profile', result.stderr)
                self.assertIn('windows', result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertEqual(self.links(), {})
                self.assertFalse((self.repo / '.generated').exists())

    def links(self):
        return {str(p.relative_to(self.root)): os.readlink(p) for p in self.root.rglob('*') if p.is_symlink()}

    def assert_plan_matches_owned_links(self, output, operation):
        planned = dict(line[len(operation) + 1:].split(' -> ', 1)
                       for line in output.splitlines() if line.startswith(operation + ' '))
        actual = {str(self.root / path): str(((self.root / path).parent / source).resolve())
                  for path, source in self.links().items()}
        self.assertEqual(planned, actual)

    def test_all_profiles_install_repeat_uninstall_and_preserve_runtime(self):
        vimrc = self.repo / 'packages/vim/.vimrc'
        with vimrc.open('a') as stream:
            stream.write('\nnnoremap <F8> :echo "shared fixture"<CR>\n')
        (self.repo / 'packages/atuin-wsl/.config/atuin/config.toml').write_text('inline_height = 37\n')
        for profile in ('mac', 'wsl', 'linux', 'windows'):
            with self.subTest(profile=profile):
                self.home = self.root / f'home for {profile}'
                self.env['HOME'] = str(self.home)
                runtime = self.home / '.local/share/atuin/history.db'
                runtime.parent.mkdir(parents=True, exist_ok=True)
                runtime.write_text('synthetic history, never imported')
                preferences = self.home / '.config/opencode/opencode.json'
                preferences.parent.mkdir(parents=True, exist_ok=True)
                preferences.write_text('synthetic server settings')
                preview = self.run_command('install', profile)
                self.assertEqual(self.links(), {})
                self.assertFalse((self.repo / '.generated' / profile).exists())
                self.run_command('install', profile, '--apply')
                first = self.links()
                self.assert_plan_matches_owned_links(preview.stdout, 'LINK')
                self.assertTrue(first)
                self.assertIn('shared fixture', (self.home / '.vimrc').read_text())
                runtime_dir = 'vimfiles' if profile == 'windows' else '.vim'
                self.assertTrue((self.home / runtime_dir / 'dotfiles-colors.vim').is_symlink())
                self.assertTrue((self.home / '.config/eza/theme.yml').is_symlink())
                self.assertTrue((self.home / '.config/bat/themes/Dotfiles.tmTheme').is_symlink())
                self.assertEqual((self.home / '.config/vim/platform.vim').exists(), profile == 'windows')
                if profile in ('wsl', 'linux'):
                    settings = tomllib.loads((self.home / '.config/atuin/config.toml').read_text())
                    self.assertEqual(settings.get('inline_height') == 37, profile == 'wsl')
                self.assertTrue((self.home / '.config/yazi/yazi.toml').is_symlink())
                yazi_theme = self.home / '.config/yazi/theme.toml'
                self.assertTrue(yazi_theme.is_symlink())
                self.assertEqual(yazi_theme.read_bytes(), (self.repo / 'packages/yazi/.config/yazi/theme.toml').read_bytes())
                atuin_theme = self.home / '.config/atuin/themes/dotfiles.toml'
                self.assertEqual(atuin_theme.is_symlink(), profile != 'mac')
                if profile != 'mac':
                    config = tomllib.loads((self.home / '.config/atuin/config.toml').read_text())
                    self.assertEqual(config['theme']['name'], atuin_theme.stem)
                    self.assertEqual(tomllib.loads(atuin_theme.read_text())['theme'], config['theme'])
                    self.assertEqual(atuin_theme.read_bytes(),
                                     (self.repo / 'packages/atuin/.config/atuin/themes/dotfiles.toml').read_bytes())
                opencode = self.home / '.config/opencode/plugins/personal-ui/vendor/LICENSE'
                self.assertTrue(opencode.is_symlink())
                self.assertTrue((preferences.parent / 'themes/dotfiles.json').is_symlink())
                self.assertEqual((self.home / '.local/bin/wsl-open').is_symlink(), profile == 'wsl')
                self.assertFalse((self.home / '.tmux/remote-colors.tmux').is_symlink())
                self.assertEqual((self.home / '.config/skim/dotfiles.colors').is_symlink(), profile != 'mac')
                self.assertEqual((self.home / '.config/bash/flyline.colors').is_symlink(), profile in ('linux', 'wsl'))
                self.assertEqual((self.home / '.config/powershell/psreadline.colors.json').is_symlink(), profile == 'windows')
                navi = self.home / '.config/navi'
                self.assertEqual((navi / 'cheats/docker.cheat').is_symlink(), profile != 'mac')
                for adapter in ('init.bash', 'bin/navi', 'bin/fzf'):
                    self.assertEqual((navi / adapter).is_symlink(), profile in ('linux', 'wsl'))
                if profile == 'wsl':
                    self.assertFalse((self.home / '.wezterm.lua').exists())
                if profile == 'linux':
                    self.assertTrue((self.home / '.bashrc').is_symlink())
                    self.assertFalse((self.home / '.tmux/platform.conf').exists())
                expected_colors = {
                    'mac': {'colors.lua', 'colors.tmux'},
                    'wsl': {'colors.tmux'},
                    'linux': {'colors.lua', 'colors.tmux'},
                    'windows': {'colors.lua', 'colors.json'},
                }[profile]
                self.assertEqual({path.name for path in (self.home / '.config/dotfiles').glob('colors.*')},
                                 expected_colors)
                color_sets = self.home / '.config/dotfiles/colors'
                self.assertEqual((color_sets / 'active').read_text().strip(), 'vscode-dark-modern')
                self.assertTrue((color_sets / 'vscode-dark-modern.toml').is_symlink())
                if profile == 'windows':
                    self.assertTrue((self.pwsh / 'profile.ps1').is_symlink())
                    self.assertTrue((self.winps / 'Microsoft.PowerShell_profile.ps1').is_symlink())
                    self.assertTrue((self.nu / 'dotfiles-atuin.nu').is_symlink())
                    self.assertTrue((self.home / 'vimfiles/autoload/plug.vim').is_symlink())
                    self.assertFalse((self.home / '.vim/autoload/plug.vim').exists())
                    self.assertFalse((self.home / 'Documents').exists())
                self.run_command('install', profile, '--apply')
                self.assertEqual(self.links(), first)
                preview = self.run_command('uninstall', profile)
                self.assert_plan_matches_owned_links(preview.stdout, 'UNLINK')
                self.assertEqual(self.links(), first)
                self.run_command('uninstall', profile, '--apply')
                self.assertEqual(self.links(), {})
                self.run_command('uninstall', profile, '--apply')
                self.assertEqual(self.links(), {})
                self.assertTrue((self.repo / '.generated' / profile / 'yazi/.config/yazi/yazi.toml').is_file())
                for name in expected_colors:
                    group = 'colors-wezterm' if (profile, name) == ('linux', 'colors.lua') else 'colors'
                    self.assertTrue((self.repo / '.generated' / profile / group / '.config/dotfiles' / name).is_file())
                self.assertEqual(runtime.read_text(), 'synthetic history, never imported')
                self.assertEqual(preferences.read_text(), 'synthetic server settings')

    def test_windows_without_nu_or_atuin_still_links_configuration(self):
        env = self.env | {'DOTFILES_SKIP_NU': '1'}
        del env['DOTFILES_NU_AUTOLOAD'], env['DOTFILES_NU_INIT_FILE']
        self.run_command('install', 'windows', '--apply', '--summary', env=env)
        self.assertFalse(self.nu.exists())
        self.assertTrue((self.home / '.config/atuin/config.toml').is_symlink())
        self.assertTrue((self.pwsh / 'profile.ps1').is_symlink())

    def test_linux_upgrade_keeps_installed_links(self):
        profile = self.repo / 'profiles/linux'
        current = profile.read_text()
        profile.write_text('common\nbash\nvim\ntmux\nstarship\natuin\nyazi\n')
        themes = [self.home / '.config/yazi/theme.toml', self.home / '.config/atuin/themes/dotfiles.toml']
        self.run_command('install', 'linux', '--apply')
        for theme in themes:
            generated = theme.resolve()
            theme.unlink()  # Existing installations only have the merged config files.
            generated.unlink()
        old = self.links()
        profile.write_text(current)
        preview = self.run_command('install', 'linux')
        self.assertIn('colors.lua', preview.stdout)
        for theme in themes:
            self.assertIn(str(theme), preview.stdout)
        self.assertEqual(self.links(), old)
        self.run_command('install', 'linux', '--apply')
        self.assertLess(old.items(), self.links().items())
        for path in ('.wezterm.lua', '.config/dotfiles/colors.lua', '.config/bash/flyline.bash',
                     '.config/navi/cheats/docker.cheat'):
            self.assertTrue((self.home / path).is_symlink(), path)
        subprocess.run(['git', 'init', '-q', '--template=', str(self.repo)], check=True, env=self.env)
        result = subprocess.run(
            ['bash', '--noprofile', '--norc', '-ic', 'source ~/.bashrc; dot status --short -- profiles/linux'],
            cwd=self.home, env=self.env | {'PATH': '/usr/bin:/bin'}, text=True, capture_output=True,
        )
        self.assertEqual(result.stdout.strip(), '?? profiles/linux', result.stderr)

    def test_linux_reports_existing_bashrc_without_publishing(self):
        bashrc = self.home / '.bashrc'
        bashrc.write_text('# existing Bash settings\n')
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('install', 'linux', mode, success=False)
                self.assertIn(str(bashrc), result.stderr)
                self.assertEqual(bashrc.read_text(), '# existing Bash settings\n')
                self.assertEqual(self.links(), {})
                self.assertFalse((self.repo / '.generated/linux').exists())

    def test_color_set_changes_only_on_apply_and_invalid_selection_changes_nothing(self):
        catalog = self.repo / 'packages/common/.config/dotfiles/colors'
        alternate = catalog / 'alternate.toml'
        alternate.write_text((catalog / 'vscode-dark-modern.toml').read_text().replace('#007acc', '#123456'))
        self.run_command('install', 'mac', '--apply')
        target = self.home / '.config/dotfiles'
        active = [target / 'colors.lua', target / 'colors.tmux', self.home / '.config/yazi/theme.toml']
        before = [path.read_bytes() for path in active]
        links = self.links()
        selector = catalog / 'active'
        selector.write_text('alternate\n')
        self.run_command('install', 'mac', '--dry-run')
        self.assertEqual([path.read_bytes() for path in active], before)
        self.run_command('install', 'mac', '--apply')
        self.assertEqual(self.links(), links)
        for path in active:
            self.assertIn('#123456', path.read_text())
        before = [path.read_bytes() for path in active]
        selector.write_text('not-present\n')
        result = self.run_command('install', 'mac', '--apply', success=False)
        self.assertIn(str(catalog / 'not-present.toml'), result.stderr)
        self.assertEqual([path.read_bytes() for path in active], before)
        self.assertEqual(self.links(), links)
        selector.write_text('alternate\n')
        alternate.write_text(alternate.read_text().replace('#123456', 'invalid'))
        result = self.run_command('install', 'mac', '--apply', success=False)
        self.assertIn(str(alternate), result.stderr)
        self.assertEqual([path.read_bytes() for path in active], before)
        self.assertEqual(self.links(), links)
        generated = [path.resolve() for path in active]
        self.run_command('uninstall', 'mac', '--apply')
        self.assertEqual(self.links(), {})
        self.assertEqual([path.read_bytes() for path in generated], before)

    def test_conflicts_in_any_target_stop_before_linking_or_render_publication(self):
        for target in [self.home / '.vimrc', self.pwsh / 'profile.ps1',
                       self.home / '.config/yazi/theme.toml', self.home / '.config/atuin/themes/dotfiles.toml',
                       self.winps / 'profile.ps1', self.nu / 'dotfiles-atuin.nu']:
            with self.subTest(target=target):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('existing user configuration')
                result = self.run_command('install', 'windows', '--apply', success=False)
                self.assertIn(str(target), result.stderr)
                self.assertIn('expected', result.stderr)
                self.assertEqual(self.links(), {})
                self.assertFalse((self.repo / '.generated').exists())
                self.assertEqual(target.read_text(), 'existing user configuration')
                target.unlink()

    def test_foreign_and_broken_links_are_not_adopted(self):
        link = self.home / '.vimrc'
        for destination in ['missing', str(ROOT / 'packages/vim/.vimrc')]:
            link.symlink_to(destination)
            self.run_command('install', 'mac', '--apply', success=False)
            self.run_command('uninstall', 'mac', '--apply')
            self.assertEqual(os.readlink(link), destination)
            link.unlink()

    def test_uninstall_preserves_replaced_files_and_foreign_links(self):
        self.run_command('install', 'mac', '--apply')
        vim = self.home / '.vimrc'
        vim.unlink()
        vim.write_text('user replacement')
        terminal = self.home / '.wezterm.lua'
        terminal.unlink()
        terminal.symlink_to('foreign-source')
        result = self.run_command('uninstall', 'mac', '--apply')
        self.assertIn('KEEP', result.stderr)
        self.assertEqual(vim.read_text(), 'user replacement')
        self.assertEqual(os.readlink(terminal), 'foreign-source')
        self.assertEqual(len(self.links()), 1)

    def test_uninstall_rejects_stow_cleanup_of_unselected_dangling_link(self):
        self.run_command('install', 'mac', '--apply')
        extra = self.home / 'dangling link from unselected bash'
        extra.symlink_to(os.path.relpath(self.repo / 'packages/bash/missing', extra.parent))
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('uninstall', 'mac', mode, success=False)
                self.assertIn(str(extra), result.stderr)
                self.assertEqual(self.links(), before)

    def test_uninstall_rejects_stow_unlink_of_folded_directory_kept_by_manifest(self):
        self.run_command('install', 'mac', '--apply')
        folded = self.home / '.vim'
        folded.rename(self.root / 'unfolded-vim')
        folded.symlink_to(os.path.relpath(self.repo / 'packages/vim/.vim', folded.parent),
                          target_is_directory=True)
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('uninstall', 'mac', mode, success=False)
                self.assertIn(f'Unexpected Stow UNLINK: {folded}', result.stderr)
                self.assertEqual(self.links(), before)

    def test_matching_absolute_symlink_is_foreign_for_install_and_uninstall(self):
        self.run_command('install', 'mac', '--apply')
        watched = self.home / '.vimrc'
        source = self.repo / 'packages/vim/.vimrc'
        watched.unlink()
        watched.symlink_to(source)
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('install', 'mac', mode, success=False)
                self.assertIn(str(watched), result.stderr)
                self.assertIn('absolute symlink', result.stderr)
                self.assertEqual(self.links(), before)
        preview = self.run_command('uninstall', 'mac', '--dry-run')
        self.assertIn(f'KEEP {watched}', preview.stderr)
        self.assertIn('absolute symlink', preview.stderr)
        self.assertNotIn(f'UNLINK {watched} ->', preview.stdout)
        self.run_command('uninstall', 'mac', '--apply')
        self.assertEqual(self.links(), {str(watched.relative_to(self.root)): str(source)})

    def test_stow_target_markers_block_install_and_uninstall_without_changes(self):
        rendered = self.repo / '.generated/mac/yazi/.config/yazi/yazi.toml'
        for name in ('.nonstow', '.stow'):
            with self.subTest(marker=name):
                marker = self.home / '.config' / name
                marker.parent.mkdir(exist_ok=True)
                marker.write_text('user marker')
                before = rendered.read_bytes() if rendered.exists() else None
                children = list(self.home.iterdir())
                for mode in ('--dry-run', '--apply'):
                    with self.subTest(command='install', mode=mode):
                        result = self.run_command('install', 'mac', mode, success=False)
                        self.assertIn(str(marker), result.stderr)
                        self.assertEqual(self.links(), {})
                        self.assertEqual(rendered.read_bytes() if rendered.exists() else None, before)
                        self.assertEqual(list(self.home.iterdir()), children)
                        self.assertEqual(marker.read_text(), 'user marker')
                marker.unlink()
                self.run_command('install', 'mac', '--apply')
                marker.write_text('user marker')
                before = self.links()
                active = self.home / '.config/yazi/yazi.toml'
                content = active.read_bytes()
                for mode in ('--dry-run', '--apply'):
                    with self.subTest(command='uninstall', mode=mode):
                        result = self.run_command('uninstall', 'mac', mode, success=False)
                        self.assertIn(str(marker), result.stderr)
                        self.assertEqual(self.links(), before)
                        self.assertEqual(active.read_bytes(), content)
                        self.assertEqual(marker.read_text(), 'user marker')
                marker.unlink()
                self.run_command('uninstall', 'mac', '--apply')

    def test_target_marker_that_blocks_no_planned_install_operation_leaves_links_alone(self):
        self.run_command('install', 'mac', '--apply')
        marker = self.home / '.config/zsh/.nonstow'
        marker.touch()
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            result = self.run_command('install', 'mac', mode)
            self.assertNotIn('LINK ', result.stdout)
            self.assertTrue(marker.is_file())
            self.assertEqual(self.links(), before)

    def test_symlink_marker_cannot_change_protection_between_uninstall_groups(self):
        (self.repo / 'profiles/mac').write_text('common\nextra\n')
        source = self.repo / 'packages/extra'
        (source / 'guarded').mkdir(parents=True)
        (source / 'guarded/config').touch()
        (source / 'loose-config').touch()
        self.run_command('install', 'mac', '--apply')
        guarded = self.home / 'guarded'
        (guarded / 'config').unlink()
        marker = guarded / '.nonstow'
        marker.symlink_to('../.editorconfig')
        extra = guarded / 'unselected'
        extra.symlink_to(os.path.relpath(self.repo / 'packages/bash/missing', guarded))
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('uninstall', 'mac', mode, success=False)
                self.assertIn(str(marker), result.stderr)
                self.assertIn('symlink', result.stderr)
                self.assertEqual(self.links(), before)

    def test_install_and_uninstall_validate_spaces_in_relative_stow_paths(self):
        path = Path('extra settings/a file.conf')
        source = self.repo / 'packages/common' / path
        source.parent.mkdir()
        source.touch()
        target = self.home / path
        preview = self.run_command('install', 'mac')
        self.assertIn(f'LINK {target} -> {source}', preview.stdout)
        self.run_command('install', 'mac', '--apply')
        self.assert_plan_matches_owned_links(preview.stdout, 'LINK')
        preview = self.run_command('uninstall', 'mac')
        self.assertIn(f'UNLINK {target} -> {source}', preview.stdout)
        self.assert_plan_matches_owned_links(preview.stdout, 'UNLINK')
        self.run_command('uninstall', 'mac', '--apply')
        self.assertEqual(self.links(), {})

    def test_ambiguous_stow_link_diagnostic_fails_closed(self):
        name = 'ambiguous => file.conf'
        (self.repo / 'packages/opencode' / name).touch()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('install', 'windows', mode, success=False)
                self.assertIn(f'Ambiguous Stow operation at {self.home / name}', result.stderr)
                self.assertFalse((self.repo / '.generated').exists())
                self.assertEqual(list(self.home.iterdir()), [])
                self.assertFalse(self.pwsh.exists())
                self.assertFalse(self.winps.exists())
                self.assertFalse(self.nu.exists())

    def test_uninstall_rejects_line_break_in_a_dangling_symlink_name(self):
        self.run_command('install', 'mac', '--apply')
        name = 'extra\nUNLINK: .editorconfig'
        extra = self.home / name
        extra.symlink_to(os.path.relpath(self.repo / 'packages/bash/missing', self.home))
        before = self.links()
        for mode in ('--dry-run', '--apply'):
            with self.subTest(mode=mode):
                result = self.run_command('uninstall', 'mac', mode, success=False)
                self.assertIn(f'{str(extra)!r}', result.stderr)
                self.assertEqual(self.links(), before)

    def test_preview_never_publishes_updated_generated_configuration(self):
        self.run_command('install', 'wsl', '--apply')
        active = self.home / '.config/atuin/config.toml'
        before = active.read_bytes()
        source = self.repo / 'packages/atuin-wsl/.config/atuin/config.toml'
        source.write_text(source.read_text() + '\nnew_setting = "example"\n')
        self.run_command('install', 'wsl', '--dry-run')
        self.assertEqual(active.read_bytes(), before)
        self.run_command('install', 'wsl', '--apply')
        self.assertIn(b'new_setting', active.read_bytes())

    def test_uninstall_needs_no_renderer_dependency(self):
        self.run_command('install', 'mac', '--apply')
        (self.repo / 'scripts/dotfiles/core/render-config.py').unlink()
        self.run_command('uninstall', 'mac', '--apply')
        self.assertEqual(self.links(), {})

    def test_stow_user_options_cannot_enable_adoption(self):
        (self.home / '.stowrc').write_text('--adopt\n')
        file = self.home / '.vimrc'
        file.write_text('do not adopt')
        source = (self.repo / 'packages/vim/.vimrc').read_bytes()
        self.run_command('install', 'mac', '--apply', success=False)
        self.assertEqual((self.repo / 'packages/vim/.vimrc').read_bytes(), source)
        self.assertEqual(file.read_text(), 'do not adopt')

    def test_folded_legacy_directory_link_is_reported(self):
        (self.home / '.tmux').symlink_to(self.repo / 'packages/tmux/.tmux', target_is_directory=True)
        result = self.run_command('install', 'mac', '--apply', success=False)
        self.assertIn('not a real directory', result.stderr)

    def test_generated_symlink_is_rejected(self):
        (self.repo / '.generated').symlink_to(self.root / 'foreign')
        result = self.run_command('install', 'mac', '--apply', success=False)
        self.assertIn('Generated path', result.stderr)
        self.assertFalse((self.root / 'foreign').exists())

    def test_interface_validation_and_no_download_preview(self):
        self.run_command('install', 'mac', '--dry-run', '--apply', success=False)
        self.run_command('check-tools', 'mac', '--dry-run', success=False)
        self.run_command('install-flyline', 'mac', success=False)
        self.run_command('install-flyline', 'linux')
        self.run_command('install-flyline', 'wsl')
        self.assertFalse((self.home / '.local').exists())

    def test_invalid_profile_packages_and_overlay_rules(self):
        profile = self.repo / 'profiles/mac'
        for name in ('tmux-linux', 'tmux-linux-remote'):
            (self.repo / 'packages' / name).mkdir()
        for content in ['', 'common\ncommon\n', 'missing\n', '../common\n',
                        'tmux\ntmux-linux\n', 'tmux\ntmux-linux-remote\n',
                        'tmux-mac\n', 'tmux\ntmux-wsl\n', 'tmux\npsmux\n']:
            with self.subTest(content=content):
                profile.write_text(content)
                self.run_command('install', 'mac', '--apply', success=False)
                self.assertEqual(self.links(), {})

    def test_colliding_packages_are_rejected_before_any_links(self):
        duplicate = self.repo / 'packages/extra/.editorconfig'
        duplicate.parent.mkdir()
        duplicate.write_text('synthetic duplicate target')
        with (self.repo / 'profiles/mac').open('a') as stream:
            stream.write('extra\n')
        result = self.run_command('install', 'mac', '--apply', success=False)
        self.assertIn('collide', result.stderr)
        self.assertEqual(self.links(), {})
        self.assertFalse((self.repo / '.generated').exists())

    def fixture_is_case_insensitive(self, directory):
        probe = directory / 'case-fixture-probe'
        probe.touch()
        try:
            return (directory / 'CASE-FIXTURE-PROBE').exists()
        finally:
            probe.unlink()

    def test_profile_collision_follows_actual_target_case_semantics(self):
        insensitive = self.fixture_is_case_insensitive(self.home)
        original = self.home / '.editorconfig'
        alternate = self.home / '.EDITORCONFIG'
        source = self.repo / 'packages/extra' / alternate.name
        source.parent.mkdir()
        source.write_text('synthetic alternate spelling')
        with (self.repo / 'profiles/mac').open('a') as stream:
            stream.write('extra\n')
        if insensitive:
            for mode in ('--dry-run', '--apply'):
                with self.subTest(mode=mode):
                    result = self.run_command('install', 'mac', mode, success=False)
                    self.assertIn(str(original), result.stderr)
                    self.assertIn(str(alternate), result.stderr)
                    self.assertEqual(list(self.home.iterdir()), [])
                    self.assertFalse((self.repo / '.generated').exists())
        else:
            preview = self.run_command('install', 'mac')
            self.assertIn(f'LINK {original} ->', preview.stdout)
            self.assertIn(f'LINK {alternate} ->', preview.stdout)
            self.run_command('install', 'mac', '--apply')
            self.assert_plan_matches_owned_links(preview.stdout, 'LINK')
            self.run_command('uninstall', 'mac', '--apply')
            self.assertEqual(self.links(), {})

    def test_file_directory_profile_collision_names_both_destinations(self):
        profile = self.repo / 'profiles/mac'
        original = profile.read_text()
        names = ['.editorconfig']
        if self.fixture_is_case_insensitive(self.home):
            names.append('.EDITORCONFIG')
        for index, name in enumerate(names):
            package = f'extra{index}'
            relative = Path(name) / 'nested settings'
            source = self.repo / 'packages' / package / relative
            source.parent.mkdir(parents=True)
            source.touch()
            profile.write_text(original + package + '\n')
            for mode in ('--dry-run', '--apply'):
                with self.subTest(directory=name, mode=mode):
                    result = self.run_command('install', 'mac', mode, success=False)
                    self.assertIn(str(self.home / '.editorconfig') + ':', result.stderr)
                    self.assertIn(str(self.home / relative), result.stderr)
                    self.assertEqual(list(self.home.iterdir()), [])
                    self.assertFalse((self.repo / '.generated').exists())

    def test_redirected_windows_targets_collide_before_any_publication(self):
        target = self.root / 'Redirected Profile Data'
        redirects = [target]
        if self.fixture_is_case_insensitive(self.root):
            redirects.append(self.root / 'REDIRECTED PROFILE DATA')
        for redirected in redirects:
            env = self.env | {'DOTFILES_PWSH_TARGET': str(target), 'DOTFILES_WINPS_TARGET': str(redirected)}
            for mode in ('--dry-run', '--apply'):
                with self.subTest(target=redirected, mode=mode):
                    result = self.run_command('install', 'windows', mode, success=False, env=env)
                    name = 'Microsoft.PowerShell_profile.ps1'
                    self.assertIn(str(target / name), result.stderr)
                    self.assertIn(str(redirected / name), result.stderr)
                    self.assertFalse((self.repo / '.generated').exists())
                    self.assertEqual(list(self.home.iterdir()), [])
                    self.assertFalse(target.exists())
                    self.assertFalse(self.nu.exists())

    def test_missing_renderer_dependency_is_reported_without_setup(self):
        result = subprocess.run([sys.executable, '-S', '-B', str(self.repo / 'scripts/dotfiles/core/deploy.py'),
                                 'install', '--profile', 'mac'], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing tomli-w', result.stderr)
        self.assertFalse((self.repo / '.generated').exists())
        self.assertFalse((self.repo / '.venv').exists())
        self.assertEqual(self.links(), {})

    def test_direct_command_script_matches_frontend_and_returns_errors(self):
        frontend = self.run_command('install', 'wsl')
        direct = subprocess.run(['bash', str(self.repo / 'scripts/dotfiles/unix/commands/install.sh'),
                                 '--profile', 'wsl'], env=self.env, text=True, capture_output=True)
        self.assertEqual(direct.returncode, frontend.returncode)
        self.assertEqual(direct.stdout, frontend.stdout)
        unknown = subprocess.run(['bash', str(self.repo / 'scripts/dotfiles.sh'), 'not-a-command'],
                                 env=self.env, capture_output=True, text=True)
        self.assertEqual(unknown.returncode, 2)

    def test_unexpected_generated_members_are_rejected_without_cleanup(self):
        self.run_command('install', 'wsl', '--apply')
        active = self.home / '.config/atuin/config.toml'
        before = active.read_bytes()
        links = self.links()
        overlay = self.repo / 'packages/atuin-wsl/.config/atuin/config.toml'
        overlay.write_text(overlay.read_text() + '\naudit_change = true\n')
        for name in ('.audit-extra', '.stow-local-ignore', 'empty-directory', 'foreign-link'):
            with self.subTest(member=name):
                extra = self.repo / '.generated/wsl/yazi' / name
                if name == 'empty-directory':
                    extra.mkdir()
                elif name == 'foreign-link':
                    extra.symlink_to(self.root / 'missing-source')
                else:
                    extra.write_text('synthetic unexpected member')
                for command in ('install', 'uninstall'):
                    for mode in ('--dry-run', '--apply'):
                        result = self.run_command(command, 'wsl', mode, success=False)
                        self.assertIn(str(extra), result.stderr)
                        self.assertEqual(active.read_bytes(), before)
                        self.assertEqual(self.links(), links | ({str(extra.relative_to(self.root)): os.readlink(extra)} if extra.is_symlink() else {}))
                        self.assertTrue(os.path.lexists(extra))
                if extra.is_dir() and not extra.is_symlink():
                    extra.rmdir()
                else:
                    extra.unlink()

    def test_stow_validation_failure_never_publishes_active_results(self):
        self.run_command('install', 'wsl', '--apply')
        active = self.home / '.config/atuin/config.toml'
        before = active.read_bytes()
        links = self.links()
        overlay = self.repo / 'packages/atuin-wsl/.config/atuin/config.toml'
        overlay.write_text(overlay.read_text() + '\naudit_validation = true\n')
        (self.repo / 'packages/opencode/.stow-local-ignore').write_text('[\n')
        for mode in ('--dry-run', '--apply'):
            self.run_command('install', 'wsl', mode, success=False)
            self.assertEqual(active.read_bytes(), before)
            self.assertEqual(self.links(), links)

    def test_fresh_stow_validation_failure_creates_no_active_directories(self):
        (self.repo / 'packages/opencode/.stow-local-ignore').write_text('[\n')
        for mode in ('--dry-run', '--apply'):
            self.run_command('install', 'windows', mode, success=False)
            self.assertEqual(list(self.home.iterdir()), [])
            self.assertFalse((self.repo / '.generated').exists())
            for target in (self.pwsh, self.winps, self.nu):
                self.assertFalse(target.exists())

    def test_unselected_vim_fragment_is_a_conflict_not_a_silent_override(self):
        fragment = self.home / '.config/vim/platform.vim'
        fragment.parent.mkdir(parents=True)
        for kind in ('regular', 'broken-link'):
            if kind == 'regular':
                fragment.write_text('let g:dotfiles_vim_dir = expand("~/vimfiles")\n')
            else:
                fragment.symlink_to('missing-windows-fragment.vim')
            for profile in ('mac', 'wsl'):
                for mode in ('--dry-run', '--apply'):
                    result = self.run_command('install', profile, mode, success=False)
                    self.assertIn(str(fragment), result.stderr)
                    self.assertIn('not selected', result.stderr)
                    self.assertTrue(os.path.lexists(fragment))
                    self.assertFalse((self.repo / '.generated').exists())
            fragment.unlink()

    def test_windows_vim_manifest_includes_all_native_runtime_files(self):
        relative = Path('after/ftplugin/example.vim')
        source = self.repo / 'packages/vim/.vim' / relative
        source.parent.mkdir(parents=True)
        source.write_text('" synthetic shared runtime extension\n')
        target = self.home / 'vimfiles' / relative
        preview = self.run_command('install', 'windows')
        self.assertIn(f'LINK {target} -> {source}', preview.stdout)
        self.assertFalse(target.exists())
        self.run_command('install', 'windows', '--apply')
        uninstall = self.run_command('uninstall', 'windows')
        self.assertIn(f'UNLINK {target} -> {source}', uninstall.stdout)
        self.run_command('uninstall', 'windows', '--apply')
        self.assertFalse(os.path.lexists(target))

    def test_windows_vim_runtime_conflicts_stop_before_publication(self):
        source = self.repo / 'packages/vim/.vim/after/ftplugin/example.vim'
        source.parent.mkdir(parents=True)
        source.write_text('" synthetic shared runtime extension\n')
        target = self.home / 'vimfiles/after/ftplugin/example.vim'
        target.parent.mkdir(parents=True)
        target.write_text('" synthetic user file\n')
        for mode in ('--dry-run', '--apply'):
            result = self.run_command('install', 'windows', mode, success=False)
            self.assertIn(str(target), result.stderr)
            self.assertFalse((self.repo / '.generated').exists())
            self.assertEqual(target.read_text(), '" synthetic user file\n')

    def test_stow_ignore_rules_and_manifest_select_the_same_native_files(self):
        ignored = self.repo / 'packages/common/ignored.conf'
        ignored.write_text('synthetic ignored input')
        (self.repo / 'packages/common/.stow-local-ignore').write_text('ignored\\.conf\n')
        target = self.home / 'ignored.conf'
        target.write_text('synthetic user file')
        preview = self.run_command('install', 'wsl')
        self.assertNotIn(f'LINK {target}', preview.stdout)
        self.run_command('install', 'wsl', '--apply')
        self.assertEqual(target.read_text(), 'synthetic user file')

    def test_unselected_application_configuration_is_not_a_reserved_fragment_conflict(self):
        unrelated = self.home / '.config/wezterm/platform.lua'
        unrelated.parent.mkdir(parents=True)
        unrelated.write_text('-- synthetic application outside the WSL profile\n')
        self.run_command('install', 'wsl', '--apply')
        self.run_command('uninstall', 'wsl', '--apply')
        self.assertEqual(unrelated.read_text(), '-- synthetic application outside the WSL profile\n')

    def test_missing_owned_generated_source_reports_error_without_other_updates(self):
        self.run_command('install', 'wsl', '--apply')
        missing = self.repo / '.generated/wsl/yazi/.config/yazi/yazi.toml'
        missing.unlink()
        active = self.home / '.config/atuin/config.toml'
        before = active.read_bytes()
        overlay = self.repo / 'packages/atuin-wsl/.config/atuin/config.toml'
        overlay.write_text(overlay.read_text() + '\naudit_missing = true\n')
        for command in ('install', 'uninstall'):
            for mode in ('--dry-run', '--apply'):
                result = self.run_command(command, 'wsl', mode, success=False)
                self.assertIn(str(missing), result.stderr)
                self.assertEqual(active.read_bytes(), before)
                self.assertTrue((self.home / '.config/yazi/yazi.toml').is_symlink())


if __name__ == '__main__':
    unittest.main()
