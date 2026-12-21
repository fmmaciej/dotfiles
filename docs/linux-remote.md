# Linux over SSH

Log in normally. On a prepared host, start the environment in the directory
where you want to work:

```sh
"$HOME/.local/bin/remote-ssh" shell
```

`exit` returns to the previous shell and directory. Your usual startup files,
default shell and application configuration stay in place. Installed tools,
history and files you create persist. For links in your own HOME instead,
use [local installation](installation.md#linux).

## First install

You need a writable HOME with symlinks, Bash, Git with sparse checkout,
curl, tar, gzip, xz, `sha256sum` or `shasum`, and standard Unix utilities
such as `find`, `grep`, `sed` and `mktemp`. No sudo, system package manager,
Stow or Python is required for the session. Vim and tmux run on the host
if available. Some optional programs need extra tools, e.g. `unzip` for Yazi.

Use the [bootstrap script](../bootstrap-linux-remote.sh) from the current
`dotfiles-next` checkout. It needs compatible revisions of **both** repositories.
For local development set `DOTFILES_REPO_URL` and `REMOTE_SSH_REPO_URL`
to Git sources reachable from the server. Override `DOTFILES_BRANCH` and
`REMOTE_SSH_BRANCH` if needed; both default to `dotfiles-next`.
The bootstrap uses commits from those sources, not uncommitted changes.

Once both revisions are published, you can get the script on the server
without cloning the entire repository:

```sh
curl -fsSLo bootstrap-linux-remote.sh \
  https://raw.githubusercontent.com/fmmaciej/dotfiles/dotfiles-next/bootstrap-linux-remote.sh
```

Run the following from the directory containing the script:

```sh
bash ./bootstrap-linux-remote.sh
```

The preview shows the destinations, branches and tools without fetching
or writing. Check them, then install:

```sh
bash ./bootstrap-linux-remote.sh --apply
"$HOME/.local/bin/remote-ssh" shell
```

Apply checks the incoming profile and the Bash files it requires. It installs
Starship, fd, sd, sk, rg, eza, zoxide and bat through `remote-ssh`.
Inside the shell, try `dot status` and `remote-ssh list --installed`.
See [everyday commands](usage.md) for navigation, editing and tmux.
For RGB file previews, [build bat's cache](packages.md#file-previews-and-listings)
inside the remote session.

## Add tools

From the original login shell, install just the extras you want. If you're
already inside the managed session, `exit` first.

```sh
"$HOME/.local/bin/remote-ssh" install atuin nu yazi
"$HOME/.local/bin/remote-ssh" install navi sk
"$HOME/.local/bin/remote-ssh" install flyline
"$HOME/.local/bin/remote-ssh" shell
```

Review the installer prompt for each selection. Nu is optional: run `nu`
inside Bash, then `exit` to return. [Navi](packages/navi.md) uses skim without
a global fzf. [Flyline](packages/flyline.md) needs x86-64 Linux, glibc 2.39+,
Bash 5.3 and a compatible terminal. When the package is selected, the installed
library activates automatically on supported Linux sessions. For Readline:

```sh
REMOTE_SSH_ENABLE_FLYLINE=0 "$HOME/.local/bin/remote-ssh" shell
```

## Where things live

| Default location | Purpose |
|---|---|
| `~/.local/share/dotfiles/` | Sparse checkout: `profiles/` and the package directories selected by [`linux-remote`](../profiles/linux-remote) |
| `~/.local/share/remote-ssh/` | CLI, session launcher, installer and updater |
| `~/.local/bin/` | CLI link and managed commands |
| `~/.local/opt/` | Installed tool releases |
| `${XDG_CONFIG_HOME:-$HOME/.config}/remote-ssh/config` | Session options including `REMOTE_SSH_DOTFILES_DIR` |

The runtime reads the selected Bash core and settings directly. No local
renderer runs. Change shared settings in the [owning package](packages.md#where-to-make-a-change)
in your development checkout, then update the server after publication.
Git and SSH setup remain separate, explicit `remote-ssh` operations.

### History

The default tool set does not include Atuin. Until you [install it](#add-tools)
and start a new session, Bash uses its usual history file (normally
`~/.bash_history`). Check `echo "$REMOTE_SSH_HISTORY_BACKEND"` in the session:
`bash` uses Bash history and `atuin` uses the session's Atuin integration.

With Atuin active, Bash and Nu use the same database. A new bootstrap sets
`REMOTE_SSH_ATUIN_HISTORY=isolated`: data lives under
`${XDG_DATA_HOME:-$HOME/.local/share}/remote-ssh/atuin/data`, without importing
the account's ordinary history. Existing installations keep their policy.
`shared` and an absent setting both use shared history. Changing the setting
selects a database for a **new session**; it does not migrate old entries.
See [runtime configuration](https://github.com/fmmaciej/remote-ssh/blob/dotfiles-next/docs/shell/config.md).

## Upgrading an older installation

If your old session used bundled configuration or a profile without `bash`,
run the **current bootstrap before the first `remote-ssh update`**.
Keep the same repository URLs and branches. Preserve local changes elsewhere
first. Follow [first install](#first-install) for preview and apply. The old
updater cannot validate the new pair before replacing the runtime.

For an already migrated installation, check first, then update:

```sh
"$HOME/.local/bin/remote-ssh" update check
"$HOME/.local/bin/remote-ssh" update
"$HOME/.local/bin/remote-ssh" shell
```

`update check` leaves both checkouts in place. `update` fast-forwards dotfiles,
refreshes the selected package directories in sparse checkouts and updates
the runtime and managed tools. **Tracked edits in the remote-ssh checkout
are reset.** See [update and recovery](https://github.com/fmmaciej/remote-ssh/blob/dotfiles-next/docs/install.md#updating).

## Troubleshooting

| Symptom | Next step |
|---|---|
| `remote-ssh` not found | Use the full path above, or the bin path printed by the installer. |
| Session exits before a prompt | Check `REMOTE_SSH_DOTFILES_DIR`, `profiles/linux-remote`, the selected `bash` package and its startup files. Restore the matching sources or rerun the current bootstrap. Startup never downloads replacements. |
| Preview succeeds but apply reports a conflict | Apply also checks fetched revisions and the configured directory. Check both origins, tracking branches and the saved path before retrying. Do not overwrite another checkout. |
| Local changes, non-fast-forward or ignored files block the update | Inspect `git -C "$HOME/.local/share/dotfiles" status --ignored`. Preserve the reported files and resolve the branch or selection conflict before retrying. |
| A tool download or extraction failed | Fix the reported prerequisite and repeat the same bootstrap with `--apply`. An interrupted fresh install remembers the isolated history default. |
| Bash works but an integration is missing | Run `remote-ssh check` and `remote-ssh guide config`, then open a fresh session after installing tools or changing the profile. |

If the session cannot start, `"$HOME/.local/bin/remote-ssh" list`, `check`
and explicit tool installs still work once the CLI is installed.

## Fedora 45 archive extraction

When Docker emulates Linux amd64 on macOS ARM, GNU tar 1.35-10.fc45 can fail
on nested files in the sk and fd archives with `Function not implemented`
(`openat2` returns `ENOSYS`). If this happens, use `bsdtar` 3.8.9 as `tar`
on the installer's `PATH` only. Installation without this workaround is
unverified in that environment. The Flyline helper works with GNU tar.
Other Fedora and Linux installations do not generally need this workaround.
