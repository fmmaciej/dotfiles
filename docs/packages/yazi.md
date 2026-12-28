# Yazi

`theme.toml` uses the [shared palette](../packages.md#shared-terminal-colors)
for the current row, tabs, modes, status, markers and prompts. File icons,
file-type rules and preview syntax highlighting still come from Yazi.
Restart Yazi after refreshing the colors.

## Linux and Linux over SSH

Run `y` in Bash so the calling shell can change directories. `q` returns
the selected directory; `Q` leaves the shell where it was. Running `yazi`
directly cannot change the parent shell's directory.
Local Stow [renders the TOML](../packages.md#rendered-toml). Remote Bash
points `YAZI_CONFIG_HOME` at the selected package in the checkout.

## Windows configuration

- `YAZI_CONFIG_HOME` points at `.config/yazi`.
- Unless set by the user, `YAZI_FILE_ONE` resolves to Scoop Git's
  `usr/bin/file.exe`. It is not a global command shim.
- The native opener syntax targets Yazi 26.9+.

## Windows usage

- `y` opens Yazi and leaves PowerShell in its final directory.
- Text files open in Vim.
- Images, video and audio open in the Windows-associated application.
- Standard navigation and previews do not require fzf or zoxide.

## Optional Windows features

- The built-in fuzzy jump (`z`) requires fzf; the zoxide jump (`Z`) requires
  zoxide. Installing skim does not supply these dependencies.
- Optionally install ffmpeg, 7zip, jq and poppler for video, archive, JSON and PDF
  previews, plus ripgrep for text search.
- Image-preview passthrough inside psmux still needs native Windows verification.

[Yazi configuration](https://yazi-rs.github.io/docs/configuration/yazi/)
