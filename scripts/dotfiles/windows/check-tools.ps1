# Native Windows availability check only; no programs are executed or installed.
$Programs = @(
    'scoop', 'git', 'pwsh', 'msys2',
    'wezterm', 'psmux', 'vim', 'starship', 'yazi', 'opencode', 'atuin', 'nu',
    'sk', 'fd', 'rg', 'sd', 'bat', 'eza', 'zoxide',
    'ffmpeg', 'ffprobe', '7z', 'jq', 'pdftoppm'
)
$Missing = $false

foreach ($Program in $Programs) {
    if (Get-Command -Name $Program -ErrorAction SilentlyContinue) {
        Write-Output "OK       $Program"
    } else {
        Write-Output "MISSING  $Program (not in PATH)"
        $Missing = $true
    }
}

if ($Missing) { exit 1 }
exit 0
