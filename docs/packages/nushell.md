# Nushell

## Local deployment

Install `nu` 0.118+ on each local system. It runs deployment, rendering and
optional setup commands without loading your Nu configuration or history.
Interactive use is optional. The [package matrix](../packages.md) describes
interactive integration, not the deployment runtime.

## Linux over SSH

Install `atuin` and `nu` with [remote-ssh](../linux-remote.md#add-tools).
In a new session run `nu`; `exit` returns to Bash. The Bash function loads
the selected `nushell/config.nu` and uses a separate config home under
`${XDG_STATE_HOME:-$HOME/.local/state}/remote-ssh/nushell`. If the session
uses Atuin, it prepares a temporary Nu autoload file for that launch.
Both shells then use the [same history](../linux-remote.md#history).

## Windows launch

From PowerShell:

```powershell
nu
```

Return to PowerShell with:

```nu
exit
```

- `nu` is the native Nushell executable, not an alias or wrapper.
- PowerShell remains the default for WezTerm, psmux sessions and new panes.
- No startup profile automatically enters Nu or changes the Windows default shell.
- Nushell uses its own syntax, prompt and configuration. PowerShell functions such
  as `dot update` and `proxy-on` remain PowerShell commands; Nu inherits environment
  variables, including proxy settings, from its parent process.

## Windows Atuin integration

- `Ctrl+R` opens [Atuin](atuin.md); Up Arrow remains unchanged.
- Deployment asks `nu --no-config-file` for its user-data directory, generates
  `.generated/windows/nushell/dotfiles-atuin.nu` with `atuin init nu`, then links it
  into `vendor/autoload`. The `nushell` profile package selects this operation.
- Native Nu autoload loads this integration on launch. No edits to an existing
  `config.nu` or `env.nu`, shell replacement, history import or account login occur.
- `dot update` refreshes the generated file when Atuin is available and
  compatible. Otherwise it leaves previous links alone.

[Nushell configuration and autoload](https://www.nushell.sh/book/configuration.html)
