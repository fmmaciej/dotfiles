"""Hermetic WSL shell checks; no real app, account, or Windows process is used."""

import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest


REPO = Path(__file__).resolve().parents[2]
RC = REPO / "packages/bash/.bashrc"
OPEN = REPO / "packages/bash/.local/bin/wsl-open"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="wsl-shell-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.start = self.home / "starting directory"
        self.start.mkdir()
        self.bin = self.home / "mocks"
        self.bin.mkdir()
        (self.home / ".bashrc").symlink_to(RC)
        config = self.home / ".config/bash"
        config.mkdir(parents=True)
        (config / "flyline.bash").symlink_to(REPO / "packages/flyline/.config/bash/flyline.bash")
        self.env = {
            "HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin:/bin", "TERM": "xterm-256color",
            "TMPDIR": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"),
            "INIT_LOG": str(self.home / "init.log"), "BIND_LOG": str(self.home / "bind.log"),
        }

    def command(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def atuin(self, body, version="18.18.0"):
        self.command("atuin", f'if [[ $1 == --version ]]; then echo "atuin {version} (GO_GIT)"; exit; fi\n' + body)

    def bash(self, code, interactive=True, extra=None):
        flags = ["--noprofile", "--norc"] + (["-i"] if interactive else [])
        return subprocess.run(
            ["/bin/bash", *flags, "-c", 'source "$1"; shift; ' + code, "test", str(RC)],
            cwd=self.start, env=self.env | (extra or {}), capture_output=True, text=True,
        )


class ShellTests(Fixture):
    def test_noninteractive_does_not_initialize_tools(self):
        self.command("atuin", 'printf unexpected > "$INIT_LOG"')
        r = self.bash('[[ -z ${_DOTFILES_TOOLS_INITIALIZED+x} ]]', interactive=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.home / "init.log").exists())

    def test_missing_optional_tools_keeps_readline_and_bash_history(self):
        r = self.bash('[[ "$_DOTFILES_LINE_EDITOR" == readline && "$_DOTFILES_HISTORY_BACKEND" == bash ]] && ! declare -F kei')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_flyline_never_loads_without_a_terminal(self):
        r = self.bash('[[ $_DOTFILES_FLYLINE_STATE == skipped && $_DOTFILES_LINE_EDITOR == readline ]]')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_inherited_init_marker_does_not_disable_a_new_process(self):
        r = self.bash('[[ $_DOTFILES_LINE_EDITOR == readline && $_DOTFILES_HISTORY_BACKEND == bash ]]', extra={"_DOTFILES_TOOLS_INITIALIZED": "1", "_DOTFILES_TOOLS_PID": "0"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_reload_does_not_duplicate_paths_or_tool_initializers(self):
        self.atuin('''
printf 'atuin %s\n' "$*" >> "$INIT_LOG"
cat <<'EOS'
__atuin_initialized=true
bash_preexec_imported=defined
atuin-bind() { printf '%s\n' "$*" >> "$BIND_LOG"; }
EOS''')
        self.command("starship", '''printf 'starship %s\n' "$*" >> "$INIT_LOG"; printf '_MOCK_STARSHIP_READY=1\n' ''')
        self.command("zoxide", '''printf 'zoxide %s\n' "$*" >> "$INIT_LOG"; printf '_MOCK_ZOXIDE_READY=1\n' ''')
        r = self.bash('before="$PATH"; source "$HOME/.bashrc"; source "$HOME/.bashrc"; [[ "$PATH" == "$before" && "$_DOTFILES_HISTORY_BACKEND" == atuin && -z "$HISTFILE" ]]')
        self.assertEqual(r.returncode, 0, r.stderr)
        log = (self.home / "init.log").read_text().splitlines()
        self.assertEqual(len(log), 3)
        self.assertTrue(log[0].startswith("atuin init bash --disable-up-arrow --disable-ctrl-r --disable-ai"))
        self.assertEqual(log[1], "zoxide init bash --no-cmd")
        self.assertEqual(log[2], "starship init bash")
        bindings = (self.home / "bind.log").read_text()
        self.assertIn("-m emacs", bindings)
        self.assertIn("-m vi-insert", bindings)
        self.assertNotIn("vi-command", bindings)
        self.assertNotIn("import", "\n".join(log))
        self.assertNotIn("sync", "\n".join(log))

    def test_old_atuin_is_not_initialized_and_preserves_history_on_reload(self):
        self.atuin('echo "$*" > "$INIT_LOG"; exit 2', version="18.12.1")
        r = self.bash('source "$HOME/.bashrc"; [[ $_DOTFILES_HISTORY_BACKEND == bash && $HISTFILE == "$HOME/history" ]]',
                      extra={"HISTFILE": str(self.home / "history")})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.home / "init.log").exists())
        self.assertEqual(r.stderr.count("Atuin >= 18.18"), 1)

    def test_failed_atuin_keeps_existing_bash_history(self):
        self.atuin("exit 12")
        r = self.bash('[[ "$_DOTFILES_HISTORY_BACKEND" == bash && "$HISTFILE" == "$HOME/history" ]]', extra={"HISTFILE": str(self.home / "history")})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Atuin initialization failed", r.stderr)

    def test_atuin_without_preexec_keeps_bash_history(self):
        self.atuin("printf '%s\\n' '__atuin_initialized=true' 'atuin-bind() { :; }'")
        r = self.bash('[[ "$_DOTFILES_HISTORY_BACKEND" == bash && "$HISTFILE" == "$HOME/history" ]]', extra={"HISTFILE": str(self.home / "history")})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("preexec hooks are unavailable", r.stderr)

    def test_isolated_atuin_theme_never_replaces_files_or_redirects_history(self):
        remote = REPO / "packages/bash-linux-remote/.config/bash/remote/23-atuin.sh"
        package = REPO / "packages/atuin"
        data = self.home / "state with spaces"
        isolated = data / "remote-ssh/atuin"
        theme = isolated / "themes/dotfiles.toml"
        self.command("atuin", "exit 1")
        script = '''
            remote_ssh_dotfiles_config_file() {
                [[ $1 == atuin && -r "$PACKAGE/$2" ]] && printf '%s\\n' "$PACKAGE/$2"
            }
            source "$1"
            printf '%s|%s' "${ATUIN_HOME:-}" "${ATUIN_DB_PATH:-}"
        '''

        def start(policy, request="atuin"):
            env = self.env | {"REMOTE_SSH_ATUIN_HISTORY": policy, "REMOTE_SSH_HISTORY_REQUEST": request,
                              "PACKAGE": str(package), "XDG_DATA_HOME": str(data), "ATUIN_DB_PATH": "original"}
            result = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-ic", script, "_", remote],
                                    cwd=self.start, env=env, text=True, capture_output=True, check=True)
            self.assertEqual(result.stdout, f"{isolated}|" if policy == "isolated" else "|original")

        start("shared")
        start("isolated", "bash")
        self.assertFalse(isolated.exists())
        start("isolated")
        start("isolated")
        self.assertEqual(theme.readlink(), package / ".config/atuin/themes/dotfiles.toml")
        theme.unlink()
        theme.write_text("custom theme")
        start("isolated")
        self.assertEqual(theme.read_text(), "custom theme")
        theme.unlink()
        theme.parent.rmdir()
        theme.parent.symlink_to(self.start)
        start("isolated")
        self.assertFalse((self.start / "dotfiles.toml").is_symlink())

    def test_dot_uses_the_home_checkout_from_another_directory(self):
        self.command("git", "printf '%s\\n' \"$@\"")
        r = self.bash('dot status; dot pull --ff-only; dot log -- "two words"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), [
            "-C", str(REPO), "status", "-C", str(REPO), "pull", "--ff-only",
            "-C", str(REPO), "log", "--", "two words",
        ])

    def test_dot_routes_local_helpers_and_forwards_arguments_and_exit_status(self):
        checkout = self.home / "test checkout"
        cli = checkout / "scripts/dotfiles.sh"
        cli.parent.mkdir(parents=True)
        cli.write_text('printf "%s\\n" "$@"; exit 23\n')
        (checkout / 'bootstrap.sh').symlink_to(REPO / 'bootstrap.sh')
        self.command('uname', 'echo Linux')
        script = 'DOTFILES_REPOSITORY="$HOME/test checkout"; '
        r = self.bash(script + 'dot install-flyline --apply --archive "my release.tar.gz"')
        self.assertEqual(r.returncode, 23, r.stderr)
        self.assertEqual(r.stdout.splitlines(), [
            "install-flyline", "--profile", "linux", "--apply", "--archive", "my release.tar.gz",
        ])
        r = self.bash(script + 'dot install-flyline; dot wsl --check-host demo',
                      extra={'WSL_DISTRO_NAME': 'test'})
        self.assertEqual(r.stdout.splitlines(), [
            "install-flyline", "--profile", "wsl",
            "integrate-wsl", "--profile", "wsl", "--check-host", "demo",
        ])

    def test_dot_diagnostics_work_without_python(self):
        (self.bin / 'bash').symlink_to('/bin/bash')
        r = self.bash('PATH="$HOME/mocks"; dot check-tools; dot guide',
                      extra={'WSL_DISTRO_NAME': 'test'})
        self.assertIn('[MISSING] python3', r.stdout)
        self.assertIn('dot wsl (preview)', r.stdout)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_update_pulls_before_deploying_and_stops_on_failure(self):
        checkout = self.home / 'test checkout'
        (checkout / '.git').mkdir(parents=True)
        (checkout / 'bootstrap.sh').write_text(
            'if [[ $1 == --print-profile ]]; then echo wsl; exit; fi\n'
            'echo "$*" >> "$INIT_LOG"; exit 17\n')
        self.command('git', '''
[[ $1 == -C && $2 == "$HOME/test checkout" ]] || exit 99
if [[ $3 == symbolic-ref ]]; then echo dotfiles-next; exit; fi
echo "${*:3}" >> "$INIT_LOG"
exit "$GIT_EXIT"''')
        script = 'DOTFILES_REPOSITORY="$HOME/test checkout"; dot update'
        self.assertEqual(self.bash(script + ' --apply').returncode, 2)
        self.assertFalse((self.home / 'init.log').exists())
        self.assertEqual(self.bash(script, extra={'GIT_EXIT': '12'}).returncode, 12)
        self.assertEqual(self.bash(script, extra={'GIT_EXIT': '0'}).returncode, 17)
        self.assertEqual((self.home / 'init.log').read_text().splitlines(),
                         ['pull --ff-only', 'pull --ff-only', '--profile wsl --apply'])

    def test_remote_dot_keeps_git_aliases(self):
        self.command("git", "printf '%s\\n' \"$@\"")
        r = self.bash('''
REMOTE_SSH_DOTFILES_DIR="$DOTFILES_REPOSITORY"
remote_ssh_dotfiles_has_package() { return 1; }
source ~/.bashrc --linux-remote
dot guide
''')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["-C", str(REPO), "guide"])

    def test_yazi_changes_directory_and_removes_cwd_file(self):
        destination = self.home / "selected directory"
        destination.mkdir()
        self.command("yazi", '''
for arg; do
  case "$arg" in --cwd-file=*) file="${arg#--cwd-file=}";; esac
done
printf '%s' "$SELECTED" > "$file"
printf '%s' "$file" > "$HOME/cwd-file-path"
exit "${MOCK_EXIT:-0}"''')
        r = self.bash('y "two words" && pwd', extra={"SELECTED": str(destination)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), str(destination))
        self.assertFalse(Path((self.home / "cwd-file-path").read_text()).exists())

    def test_navi_scopes_skim_and_shared_cheats_to_the_picker(self):
        (self.home / ".config/navi").symlink_to(REPO / "packages/navi/.config/navi")
        (self.home / ".config/skim").symlink_to(REPO / "packages/skim/.config/skim")
        colors = str(self.home / ".config/skim/dotfiles.colors")
        self.command("navi", '[[ $NAVI_FINDER == fzf ]] && fzf --expect=enter')
        self.command("sk", 'printf "%s\\n" "$*" "$SKIM_OPTIONS_FILE" "$SKIM_DEFAULT_OPTIONS"')
        for extra in ({}, {"SKIM_OPTIONS_FILE": "user options", "SKIM_DEFAULT_OPTIONS": "--print-query"}):
            r = self.bash('source ~/.bashrc; navi; echo "$NAVI_PATH"; sk direct; ! type -P fzf', extra=extra)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), [
                "--bind=enter:accept(enter)", colors, "--height=40% --reverse --border",
                str(self.home / ".config/navi/cheats"), "direct", extra.get("SKIM_OPTIONS_FILE", colors),
                extra.get("SKIM_DEFAULT_OPTIONS", "--height=40% --reverse --border")])

    def test_remote_file_colors_follow_selection_and_keep_cache_outside_checkout(self):
        script = '''
            remote_ssh_dotfiles_has_package() { return 1; }
            remote_ssh_dotfiles_config_file() {
                [[ $1 == common || $SELECTED == yes ]] || return 1
                printf '%s/packages/%s/%s\\n' "$REMOTE_SSH_DOTFILES_DIR" "$1" "$2"
            }
            source "$1" --linux-remote
            printf '%s|%s|%s|%s' "$BAT_CONFIG_DIR" "$BAT_CACHE_PATH" "$BAT_THEME" "$EZA_CONFIG_DIR"
        '''
        env = self.env | {"REMOTE_SSH_DOTFILES_DIR": str(REPO), "SELECTED": "yes"}

        def start(**extra):
            return subprocess.run(["/bin/bash", "-c", script, "_", RC], cwd=self.start, env=env | extra,
                                  check=True, text=True, capture_output=True).stdout

        cache = self.home / ".cache/remote-ssh/bat"
        bat = REPO / "packages/bat/.config/bat"
        eza = REPO / "packages/eza/.config/eza"
        self.assertEqual(start(), f"{bat}|{cache}|ansi|{eza}")
        self.assertFalse(cache.exists())
        self.assertEqual(start(SELECTED="no"), "|||")
        self.assertEqual(start(BAT_THEME="Nord", EZA_CONFIG_DIR="custom"), "||Nord|custom")
        cache.mkdir(parents=True)
        (cache / "syntaxes.bin").touch()
        themes = cache / "themes.bin"
        themes.touch()
        modified = (bat / "themes/Dotfiles.tmTheme").stat().st_mtime
        os.utime(themes, (modified + 5, modified + 5))
        self.assertEqual(start(), f"{bat}|{cache}|Dotfiles|{eza}")
        os.utime(themes, (modified - 5, modified - 5))
        self.assertEqual(start(), f"{bat}|{cache}|ansi|{eza}")

    def test_remote_skim_uses_selected_checkout_and_preserves_user_options(self):
        remote = REPO / "packages/bash-linux-remote/.config/bash/remote/20-skim.sh"
        colors = REPO / "packages/skim/.config/skim/dotfiles.colors"
        script = '''
            ensure_this_file_sourced() { :; }
            have() { :; }
            remote_ssh_dotfiles_config_file() {
              [[ $SELECTED == "$1" && -r "$2" ]] && printf '%s\\n' "$PWD/$2"
            }
            source "$1"
            printf '%s|%s|%s' "$SKIM_OPTIONS_FILE" "$_REMOTE_SSH_OWNED_SKIM_OPTIONS_FILE" "$_dotfiles_skim_colors"
        '''
        for selected, user, expected in (("skim", None, f"{colors}|{colors}|{colors}"),
                                         ("skim", "private", f"private||{colors}"), ("other", None, "||")):
            env = self.env | {"SELECTED": selected}
            if user:
                env["SKIM_OPTIONS_FILE"] = user
            result = subprocess.run(["/bin/bash", "-c", script, "_", remote], cwd=REPO / "packages/skim",
                                    env=env, check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout, expected)

    def test_yazi_empty_selection_preserves_directory(self):
        self.command("yazi", "exit 0")
        r = self.bash("y && pwd")
        self.assertEqual(r.stdout.strip(), str(self.start))

    def test_yazi_failure_preserves_directory_and_exit_status(self):
        self.command("yazi", "exit 7")
        r = self.bash('y; status=$?; printf "%s\\n%s\\n" "$status" "$PWD"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["7", str(self.start)])
        self.assertFalse(list(self.home.glob("yazi-cwd.*")))

    def test_zi_uses_skim_and_does_not_call_fzf(self):
        destination = self.home / "ranked directory"
        destination.mkdir()
        self.command("zoxide", '''if [[ "$1" == init ]]; then exit 0; fi; printf '%s\n' "$SELECTED" ''')
        self.command("sk", "IFS= read -r selected; printf '%s\\n' \"$selected\"")
        self.command("fzf", 'printf unexpected > "$HOME/fzf-called"; exit 99')
        r = self.bash('zi && pwd', extra={"SELECTED": str(destination)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), str(destination))
        self.assertFalse((self.home / "fzf-called").exists())

    def test_cancelled_picker_keeps_directory(self):
        self.command("zoxide", '''if [[ "$1" == init ]]; then exit 0; fi; printf '/unused\n' ''')
        self.command("sk", "exit 130")
        r = self.bash('zi; printf "%s\\n" "$PWD"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), str(self.start))

    def test_config_files_parse_and_history_sync_is_off(self):
        atuin = tomllib.loads((REPO / "packages/atuin/.config/atuin/config.toml").read_text())
        atuin.update(tomllib.loads((REPO / "packages/atuin-wsl/.config/atuin/config.toml").read_text()))
        self.assertFalse(atuin["auto_sync"])
        self.assertFalse(atuin["enter_accept"])
        starship = tomllib.loads((REPO / "packages/starship/.config/starship.toml").read_text())
        self.assertIn("$time", starship["format"])
        yazi = tomllib.loads((REPO / "packages/yazi-wsl/.config/yazi/yazi.toml").read_text())
        base = tomllib.loads((REPO / "packages/yazi/.config/yazi/yazi.toml").read_text())
        self.assertFalse(base["mgr"]["sort_sensitive"])
        self.assertEqual(yazi["opener"]["open"][0]["run"], "wsl-open %s1")


class OpenTests(Fixture):
    def test_wslview_is_preferred(self):
        self.command("wslview", "printf '%s\\n' \"$@\"")
        r = subprocess.run([str(OPEN), "two words"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "two words")

    def test_explorer_fallback_receives_the_converted_path(self):
        self.command("wslpath", '''printf '%s\n' "$*" > "$HOME/wslpath-args"; printf '%s\n' 'C:/fixture/two words' ''')
        self.command("explorer.exe", "printf '%s\\n' \"$@\"")
        r = subprocess.run([str(OPEN), "two words"], cwd=self.start, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "C:/fixture/two words")
        self.assertEqual((self.home / "wslpath-args").read_text().strip(), f"-w {self.start}/two words")

    def test_missing_interop_is_a_clear_error(self):
        r = subprocess.run([str(OPEN), "file"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 127)
        self.assertIn("Windows interop", r.stderr)


if __name__ == "__main__":
    unittest.main()
