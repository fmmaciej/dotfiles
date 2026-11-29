# Linux remote pilot

The pilot installs an exact `remote-ssh` runtime, its managed Starship and
the shared Starship/GNU tmux config under `~/.local/share/linux-remote/`.
It exposes one public launcher, `~/.local/bin/remote-ssh`. It does not change
shell startup files, `PATH`, Git or SSH setup, or ordinary app configs. GNU
tmux is optional and provided by the host.

## Assemble a pinned bootstrap

On a developer machine, use Python 3.11+ in the `dotfiles-next` checkout.
Select a full, lowercase 40-character runtime commit that supplies
`linux-remote-abi.txt` at the repository root (`linux-remote-v1` followed by
LF). The repository must serve that exact OID; bootstrap does not fetch a moving
branch or fall back to a different revision.

```bash
# Set RUNTIME_COMMIT to the exact compatible remote-ssh commit first.
python3 scripts/dotfiles/build/build-linux-remote.py \
  --runtime-commit "$RUNTIME_COMMIT" \
  --output linux-remote-config.tar.gz

# Set RUNTIME_SOURCE and CONFIG_SOURCE to the corresponding public HTTPS
# URLs (without credentials, queries or fragments), or to absolute local
# paths for an offline fixture. CONFIG_SOURCE must serve the exact archive.
CONFIG_SHA256=$(sha256sum < linux-remote-config.tar.gz)
CONFIG_SHA256=${CONFIG_SHA256%% *}
python3 scripts/dotfiles/build/generate-linux-remote-bootstrap.py \
  --runtime-source "$RUNTIME_SOURCE" \
  --runtime-commit "$RUNTIME_COMMIT" \
  --config-source "$CONFIG_SOURCE" \
  --config-sha256 "$CONFIG_SHA256" \
  --output bootstrap-linux-remote.sh
```

`shasum -a 256` can replace `sha256sum` in the example. Both builder commands
require a new output file. The package is deterministic gzip/USTAR data, not
an installer. The bootstrap binds both the archive bytes and its runtime
header to the supplied pins. Use a bootstrap obtained through a trusted
channel: embedded pins do not authenticate the bootstrap itself. Local
inputs have the same pin, ABI and archive checks as HTTPS inputs.

## Preview, install and enter

Use Bash 3.2 or newer, Git, `curl`, GNU or BSD `tar`, `gzip`,
`sha256sum` or `shasum`, and ordinary system file/text utilities (including
`awk`, `cmp`, `find`, `grep`, `mktemp`, `od`, `sed` and `sort`). Starship
requires a matching pinned release asset for the host. The selected assets
are gzip archives; `unzip`, `xz`, Python, Stow and `sudo` are not required
on the host. Bootstrap uses unauthenticated transport without inherited Git
or curl credentials, config or proxy environment.

```bash
bash bootstrap-linux-remote.sh          # Read-only: no fetch, install or writes
bash bootstrap-linux-remote.sh --apply  # Install or retry the same pins
```

Preview reports pins, destinations and local preflight conflicts. It does not
validate the remote inputs or promise that the assets are available. Apply
publishes only after checking the private runtime, config and managed
Starship. Use the printed `remote-ssh shell` command or the quoted absolute
invocation if another command would win or the public bin is not on `PATH`.
Leave with `exit`. The pilot session is an ordinary same-account Bash, not
a sandbox; normal history can still persist.

Exit codes are `0` for a successful preview, install, or same-pin reuse,
`1` for an operational refusal or failure, and `2` for invalid arguments.

## Retry and ownership

A ready same-pin apply rechecks the checkout, stored archive and installed
configs and Starship, without a fetch or reinstall. It can also publish a
missing public launcher after verification. The pinned runtime is detached;
informational `remote-ssh update check` can report that there is no upstream.
Its optional diagnostic cache is separate from the installation receipts.
The mutating `remote-ssh update` does not upgrade the pilot.

The bootstrap uses an apply claim and byte-checked installation/readiness
markers under the private `state/` directory. When a verified runtime or
config promotion is interrupted, its receipt identifies the exact owned
payload to resume. Incomplete unrecorded staging is not reused or removed.
Catchable interruptions release the apply claim; if an uncatchable exit
leaves it, inspect the claim and any running writer before doing anything
with that state. A root that could not record its ownership, a foreign
launcher or directory redirect, unknown state and a different pin all
fail closed. A failed private install can leave partial state; retry known
phases with the same bootstrap. No rollback, implicit adoption, upgrade or
uninstall is provided. The claim protects cooperating applies, not against
a hostile process acting as the same user.
