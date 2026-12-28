# Native Windows frontend. All configuration linking uses the shared Stow engine.
[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('install', 'uninstall', 'check-tools', 'guide', 'install-flyline', 'help')]
    [string] $Command = 'help',
    [ValidateSet('windows')] [string] $Profile = 'windows',
    [switch] $DryRun,
    [switch] $Apply,
    [Alias('h')] [switch] $Help,
    [string] $MsysRoot = $env:DOTFILES_MSYS_ROOT
)
$ErrorActionPreference = 'Stop'
if ($Help -or $Command -eq 'help') {
    Write-Output 'Usage: ./scripts/dotfiles.ps1 install|uninstall|check-tools|guide -Profile windows [-DryRun|-Apply]'
    Write-Output 'Mutations default to preview. install-flyline is only supported inside WSL through dotfiles.sh.'
    return
}
if ($DryRun -and $Apply) { throw '-DryRun and -Apply are mutually exclusive.' }
if ($Command -in 'check-tools','guide' -and ($DryRun -or $Apply)) { throw "$Command has no -DryRun or -Apply options." }
if ($Command -eq 'install-flyline') { throw 'Run dotfiles.sh install-flyline --profile wsl inside WSL.' }
if ($env:OS -ne 'Windows_NT') { throw 'Use dotfiles.sh on macOS/Linux/WSL.' }
$Repository = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
. (Join-Path $PSScriptRoot 'tools.ps1')
. (Join-Path $PSScriptRoot 'deploy.ps1')
if ($Command -in 'check-tools','guide') {
    & (Join-Path $Repository 'bootstrap.ps1') -RepositoryPath $Repository -MsysRoot $MsysRoot `
        -CheckTools:($Command -eq 'check-tools') -Guide:($Command -eq 'guide')
    return
}
if (-not $MsysRoot) {
    $ScoopRoot = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $HOME 'scoop' }
    $MsysRoot = Join-Path $ScoopRoot 'apps/msys2/current'
    if (-not (Test-Path -LiteralPath $MsysRoot)) { $MsysRoot = 'C:\msys64' }
}
Invoke-DotfilesDeployment -Repository $Repository -MsysRoot $MsysRoot -Action $Command -Apply:$Apply
