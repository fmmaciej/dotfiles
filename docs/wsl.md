# Windows integration for WSL

From your [configured WSL shell](installation.md#wsl), as your Linux user:

```sh
dot wsl
dot wsl --apply
```

`dot wsl` calls `./scripts/dotfiles.sh integrate-wsl --profile wsl`.
The first command previews the links (`--dry-run` is equivalent). Add
`--config-only` to **both** commands to keep keys separate. Windows interop,
`powershell.exe` and `wslpath` must be available to discover `%USERPROFILE%`.
Use the Linux `ssh` client. No GUI or `sudo` is needed to create links.
Use a Linux HOME outside the Windows profile, owned by your user and not
writable by group or others.

## SSH

| Situation | Result |
|---|---|
| No Linux `~/.ssh` and a compatible private Windows `.ssh` | One directory link, including keys and `known_hosts`. Future changes are shared both ways. |
| `--config-only`, a local private `.ssh` directory, or unsuitable key permissions | Individual links for the available `config`, `config.d` and `known_hosts`. Use local keys or an agent accessible via `SSH_AUTH_SOCK` in WSL. |
| Existing matching link | `OK`; rerunning is safe. |
| Conflicting file, unrelated link or unsafe configuration | Stop before creating links. Review the conflict manually. |

Use portable paths such as `~/.ssh/` in Windows SSH settings. The command checks
Linux ownership and permissions, without reading key contents or changing modes.
The directory link requires a private directory (`700`), private keys (`600` or
`400`), and no extra subdirectories, server settings such as `authorized_keys`
or nested links. Configuration files and `known_hosts` must not be writable by
group or others. Review Windows ACLs separately.

If WSL reports `777` on Windows files, check [DrvFs metadata](https://learn.microsoft.com/en-us/windows/wsl/file-permissions)
and the mount options in `/etc/wsl.conf`. Correct the specific permissions
before retrying. `Include` also requires safe permissions. If you already have
a local `config`, you can keep it and add an `Include` for the Windows config
manually instead of linking it. The command does not install an agent bridge.

Check a configured alias with `ssh -G your-alias` before connecting. In
configuration-only mode, recheck links after tools replace `known_hosts`
by renaming a new file over it. To undo, inspect `ls -ld ~/.ssh` and remove
only the matching symlink(s) with `unlink`, without a trailing slash. Stow
`uninstall` leaves these links alone.

## Host names

```sh
dot wsl --check-host your-windows-only-name
```

Use a name present only in `%SystemRoot%\System32\drivers\etc\hosts` and
compare the returned addresses. This lookup runs without inspecting SSH or
modifying files. Different address sets or lookup failures return nonzero.
Matching results confirm that name only, not the underlying DNS mechanism.
With [WSL 2 DNS tunneling](https://learn.microsoft.com/en-us/windows/wsl/troubleshooting#networking-considerations-with-dns-tunneling),
Windows applies those entries to DNS queries from Linux. Keep `/etc/hosts`
local to WSL. The command does not change or verify DNS settings.

If lookup fails, check `dnsTunneling=true` under `[wsl2]` in Windows
`%USERPROFILE%\.wslconfig` and ensure `[network]` in `/etc/wsl.conf` does
not disable `generateResolvConf`. After changes, save work in all distros,
run `wsl --shutdown` from Windows, reopen WSL and retry.

## Optional Git integration

Keep Git for Linux and Git for Windows separate. For a common identity, put
only `[user]` settings in a Windows file such as `%USERPROFILE%\.git-identity`
and include it via `[include] path` in each user's Git config, using the
corresponding native path on each side. For HTTPS, see [Git Credential Manager
with WSL](https://learn.microsoft.com/en-us/windows/wsl/tutorials/wsl-git#git-credential-manager-setup).
`integrate-wsl` does not edit Git configuration.
