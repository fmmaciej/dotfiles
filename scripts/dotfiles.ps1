# Native Windows frontend. All configuration linking uses the shared Stow engine.
[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('install', 'uninstall', 'check-tools', 'install-flyline', 'help')]
    [string] $Command = 'help',
    [ValidateSet('windows')] [string] $Profile = 'windows',
    [switch] $DryRun,
    [switch] $Apply,
    [Alias('h')] [switch] $Help,
    [string] $MsysRoot
)
$ErrorActionPreference = 'Stop'
if ($Help -or $Command -eq 'help') {
    Write-Output 'Usage: ./scripts/dotfiles.ps1 install|uninstall|check-tools -Profile windows [-DryRun|-Apply]'
    Write-Output 'Mutations default to preview. install-flyline is only supported inside WSL through dotfiles.sh.'
    return
}
if ($DryRun -and $Apply) { throw '-DryRun and -Apply are mutually exclusive.' }
if ($Command -eq 'check-tools' -and ($DryRun -or $Apply)) { throw 'check-tools has no -DryRun or -Apply options.' }
if ($Command -eq 'install-flyline') { throw 'Run dotfiles.sh install-flyline --profile wsl inside WSL.' }
if ($env:OS -ne 'Windows_NT') { throw 'Use dotfiles.sh on macOS/Linux/WSL.' }
$Repository = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'dotfiles/windows/tools.ps1')
. (Join-Path $PSScriptRoot 'dotfiles/windows/deploy.ps1')
if (-not $MsysRoot) {
    $MsysRoot = & scoop prefix msys2
    if ($LASTEXITCODE -ne 0) { throw 'MSYS2 is missing. Run Windows setup first.' }
}
if ($Command -eq 'check-tools') {
    & (Join-Path $PSScriptRoot 'dotfiles/windows/check-tools.ps1')
    $NativeStatus = $LASTEXITCODE
    Invoke-Msys -MsysRoot $MsysRoot -Command 'for tool in bash perl stow cygpath python3; do command -v "$tool" >/dev/null || { echo "MISSING $tool"; exit 1; }; done'
    exit $NativeStatus
}
Invoke-DotfilesDeployment -Repository $Repository -MsysRoot $MsysRoot -Action $Command -Apply:$Apply
