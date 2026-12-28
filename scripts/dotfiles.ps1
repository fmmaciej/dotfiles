# Native Windows entry point; deployment belongs to the platform CLI.
[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('install', 'uninstall', 'check-tools', 'guide', 'install-flyline', 'help')]
    [string] $Command = 'help',
    [ValidateSet('windows')] [string] $Profile = 'windows',
    [switch] $DryRun,
    [switch] $Apply,
    [Alias('h')] [switch] $Help,
    [string] $MsysRoot
)
$ErrorActionPreference = 'Stop'
$global:LASTEXITCODE = 0
& (Join-Path $PSScriptRoot 'dotfiles/windows/cli.ps1') @PSBoundParameters
exit $LASTEXITCODE
