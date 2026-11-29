# Configuration installation

Profiles are explicit package-name lists in `profiles/`. The public entry points
`scripts/dotfiles.sh` and `scripts/dotfiles.ps1` forward arguments to their
platform CLIs. The shared Python 3.11+ deployment helper uses GNU Stow with
`--no-folding` and per-file conflict checks. PowerShell queries native destinations
and invokes that same backend through MSYS2.

## Script layout

```text
scripts/
├── dotfiles.sh                 # public Unix entry point
├── dotfiles.ps1                # public Windows entry point
└── dotfiles/
    ├── core/                   # shared deployment, renderer and dependencies
    ├── unix/
    │   ├── cli.sh              # command routing
    │   ├── commands/           # individual command entry points
    │   └── lib/                # runtime and Unix tool helpers
    ├── windows/
    │   ├── cli.ps1             # command routing and validation
    │   ├── bootstrap.ps1       # checkout, host and plugin setup helpers
    │   ├── tools.ps1           # Scoop/MSYS2 tool setup
    │   ├── deploy.ps1          # native paths and MSYS2 bridge
    │   └── check-tools.ps1
    ├── build/                  # linux-remote package/bootstrap generators
    └── test.py                 # portable test runner
```

The root `bootstrap.ps1` remains the Windows setup entry point. `build/` produces
distribution artifacts; it does not deploy a workstation profile.

## Setup versus deployment

Prepare the renderer explicitly in the checkout:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/dotfiles/core/requirements-render.txt
```

The shell frontend selects `.venv/bin/python`, falling back to `python3` for
commands that need only the standard library. `DOTFILES_PYTHON` explicitly selects
another interpreter. Python must be 3.11+. Missing renderer dependencies are
reported; preview/check/uninstall never install them. Windows bootstrap explicitly
prepares the MSYS2 Python environment.

Install/check/uninstall commands are shown in the [README](../README.md). Help:

```sh
./scripts/dotfiles.sh --help
./scripts/dotfiles.sh install --help
./scripts/dotfiles/unix/commands/uninstall.sh --help
```

## Conflict protection

Installation checks every destination and detects collisions across the entire
profile, including file/directory collisions and redirected Windows targets.
Case-only aliases are checked using the destination's filename case policy, not
the selected profile or the staging volume. If that policy cannot be determined
for a possible collision, the installer stops rather than guessing. Collision
diagnostics identify both paths.

Ordinary files, foreign or broken symlinks, and symlinked parent directories are
conflicts. An absolute symlink is foreign even if it points to the expected
source. The diagnostic reports the exact path, observed object and expected
source. No file is adopted, removed, backed up or migrated automatically.

The manifest uses Stow's actual native filename selection, including ignore rules:
Stow first simulates each native package into a disposable empty target and the
helper records that projection. This avoids imposing the staging volume's filename
case behavior on a real target.
The same manifest supplies preview, conflict checks, install and uninstall. Native
Vim maps the entire shared `.vim/` runtime tree into `vimfiles/` on Windows.

Generated packages have an explicit file allowlist. Unexpected files, empty
directories, symlinks or Stow control files stop both install and uninstall with
an exact path; they are never cleaned up automatically. Known automatic runtime
fragments not selected for a chosen application are conflicts too (for example,
`.config/vim/platform.vim` under the `mac` or `wsl` profile). Unselected applications
are not scanned.

Both preview and apply render into disposable storage and compare GNU Stow's
simulated operations with the manifest **before publishing any active bytes,
creating active directories or applying any Stow group**. Preflight checks the
paths and sources of new links and the paths of removals; extra, missing or
ambiguous operations stop the entire command. A `.nonstow` or `.stow` marker that
blocks a planned operation is reported by its exact path and left in place.
Symlink markers in directories an effective group will visit are rejected:
their referents can change during publication or between Stow groups.

Existing generated package trees can be used for simulation because Stow checks
structure, not TOML content. Fresh packages use staged inputs; missing target
directories use disposable empty targets. Only then does apply atomically
replace changed generated files and run real Stow. Windows prepares Nu init in
temporary storage too. Preview never changes active files, links or `.generated/`
deployment outputs.

Stow options are isolated from the user's `.stowrc` and global ignore file. The
simulation protocol was verified with GNU Stow 2.4.1. Spaces in paths are
supported; the tool rejects unrecognized diagnostics, ambiguous ` => ` link
records and Stow paths that contain line breaks rather than guessing.

The whole installation is not a filesystem transaction: a concurrent change or
I/O error after preflight can leave a partially applied operation. Stop, inspect
the exact error and rerun after resolving it; no automatic rollback is attempted.
Do not run concurrent installations into the same HOME/checkout.

## Uninstall and profile changes

Uninstall uses the current profile and currently available package sources with
`stow --delete`. It never rerenders or downloads anything. Generated outputs remain
in `.generated/<profile>/`, so keep that directory and the checkout until after
uninstall. It does not discover installations from historical checkouts/profiles.
If an owned link points at a missing generated source, deployment/uninstall stops
with the missing source path. Restore it before rerunning; it does not silently
claim success or regenerate it during uninstall.

Ordinary files and foreign links are reported as `KEEP`. If Stow would remove
anything outside the manifest (for example, a dangling link into an unselected
package or a folded directory link), uninstall stops before removing any links.
Programs, plugins, histories, credentials, app data and generated files remain.
Empty real directories may remain. Uninstall does not restore previous settings.

To change profiles: uninstall the old profile, review any remaining conflicts,
then install the new profile. One profile per HOME is supported.

## Native Windows destinations

- Query PowerShell 7's `$PROFILE.CurrentUserAllHosts` and Windows PowerShell's own
  `$PROFILE.CurrentUserAllHosts`; never assume a fixed Documents directory.
- Query `$nu.data-dir/vendor/autoload` through `nu --no-config-file --commands`.
- Generate Nu integration using `atuin init nu --disable-up-arrow --disable-ai`;
  Stow links the generated result instead of writing an active user file.
- Native Vim's `vimfiles/autoload/plug.vim` links to the same vendored source as
  Unix Vim's `.vim/autoload/plug.vim`.
- MSYS2 uses `winsymlinks:nativestrict`; no junction/hardlink/copy fallback.

The adapter passes queried paths to the backend; the shell frontend is the native
entry point inside WSL. Uninstall still needs Nu and both PowerShell editions to
query their current destinations, but does not call `atuin init`.

## Development checks

```sh
node --test tests/opencode/*.test.mjs
.venv/bin/python -B scripts/dotfiles/test.py
```

Native/mock PowerShell checks live in `tests/powershell/Test-*.ps1`; execute each in
a separate `pwsh -NoProfile -File` process. Portable tests use disposable HOME and
checkout copies; they never deploy into the active HOME. Platform limitations are
recorded in [verification results](dotfiles-next-verification.md).
