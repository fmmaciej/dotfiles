# Read shared colors directly; psmux does not depend on a terminal's environment.
$ErrorActionPreference = 'Stop'
$Session = $env:PSMUX_TARGET_SESSION
if ([string]::IsNullOrWhiteSpace($Session)) { throw 'psmux theme: missing server session context.' }
$SessionTarget = '=' + $Session
$Path = Join-Path $HOME '.config/dotfiles/colors.json'
if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
$Colors = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
foreach ($Name in @('bg', 'fg', 'accent', 'dimfg', 'border', 'surface', 'active_fg')) {
    if ($Colors.$Name -isnot [string] -or $Colors.$Name -notmatch '\A#[0-9a-fA-F]{6}\z') {
        throw "psmux theme: invalid color '$Name' in $Path."
    }
}

$Options = [ordered]@{
    '@bg' = $Colors.bg
    '@fg' = $Colors.fg
    '@accent' = $Colors.accent
    '@dimfg' = $Colors.dimfg
    'status-style' = "fg=$($Colors.fg),bg=$($Colors.bg)"
    'window-status-style' = "fg=$($Colors.dimfg),bg=$($Colors.bg)"
    'window-status-current-style' = "fg=$($Colors.active_fg),bg=$($Colors.accent),bold"
    'pane-border-style' = "fg=$($Colors.border)"
    'pane-active-border-style' = "fg=$($Colors.accent)"
    'message-style' = "fg=$($Colors.fg),bg=$($Colors.surface)"
    'mode-style' = "fg=$($Colors.fg),bg=$($Colors.surface)"
    'clock-mode-colour' = $Colors.accent
}
foreach ($Option in $Options.GetEnumerator()) {
    & psmux -t $SessionTarget set-option -g $Option.Key $Option.Value
    if ($LASTEXITCODE -ne 0) { throw "psmux: could not apply theme option $($Option.Key)" }
}
