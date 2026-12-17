# Nushell integration input

For `linux-remote`, `remote-ssh shell` launches `nu` with the adjacent
`config.nu` and separate Nushell state. If Atuin owns history in that Bash
session, the child Nushell uses the same Atuin settings and database.

The Windows adapter generates Atuin's Nu integration with
`atuin init nu --disable-up-arrow --disable-ai`. It publishes the result as
`.generated/windows/nushell/dotfiles-atuin.nu` and Stow links it into Nu's queried
`vendor/autoload` directory. This README is not deployed.

Nu is launched manually. No existing `config.nu`, `env.nu` or history is modified.
