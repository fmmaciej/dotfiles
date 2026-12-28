# Synthetic Atuin/Nushell checks. Never run real history, sync, login or shells.
$ErrorActionPreference = 'Stop'
$Repository = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path $Repository 'scripts/dotfiles/windows/deploy.ps1')

function Assert-True {
    param([bool] $Condition, [string] $Message)
    if (-not $Condition) { throw $Message }
}

$Fixture = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-atuin-test-' + [guid]::NewGuid().ToString('N'))
$SavedHome = $HOME
$SavedConfig = $env:ATUIN_CONFIG_DIR
$script:AtuinAvailable = $true
$script:AtuinExit = 0
$script:NuExit = 0
$script:AtuinCalls = [Collections.Generic.List[object]]::new()
$script:NuCalls = [Collections.Generic.List[object]]::new()
$script:KeyHandlers = @{}

function Get-Command {
    param([string] $Name, [object] $ErrorAction)
    if ($Name -eq 'sk' -or ($Name -eq 'atuin' -and $script:AtuinAvailable)) {
        [pscustomobject]@{ Name = $Name }
    }
}
function Get-Module {
    param([string] $Name, [switch] $ListAvailable)
    if ($Name -eq 'PSReadLine') { [pscustomobject]@{ Name = $Name } }
}
function Import-Module { param([string] $Name) }
function Set-PSReadLineKeyHandler {
    param([string] $Chord, [string] $BriefDescription, [string] $LongDescription, [scriptblock] $ScriptBlock)
    $script:KeyHandlers[$Chord] = @{} + $PSBoundParameters
}
function atuin {
    $script:AtuinCalls.Add(@($args))
    $global:LASTEXITCODE = $script:AtuinExit
    if ($script:AtuinExit -ne 0) { return }
    if (($args -join '|') -eq 'init|powershell|--disable-up-arrow|--disable-ai') {
        return 'Set-PSReadLineKeyHandler -Chord Ctrl+r -BriefDescription AtuinSearch -ScriptBlock { }'
    }
    if (($args -join '|') -eq 'init|nu|--disable-up-arrow|--disable-ai') {
        return '# synthetic Nu integration; never evaluated'
    }
    throw 'Unexpected Atuin invocation: only init is allowed'
}
function nu {
    $script:NuCalls.Add(@($args))
    Assert-True ($args.Count -eq 3 -and $args[0] -eq '--no-config-file' -and $args[1] -eq '--commands') 'Bootstrap must not start interactive Nu or read its user configuration'
    Assert-True ($args[2] -eq '$nu.data-dir | path join "vendor" "autoload"') 'Ask Nu for its own autoload location'
    $global:LASTEXITCODE = $script:NuExit
    if ($script:NuExit -eq 0) { return $script:Autoload }
}

try {
    Set-Variable -Name HOME -Value (Join-Path $Fixture 'home with spaces') -Force
    New-Item -ItemType Directory -Path $HOME -Force | Out-Null
    $script:Autoload = Join-Path $Fixture 'AppData - fixture [test]/nushell/vendor/autoload'
    $env:ATUIN_CONFIG_DIR = $null
    $Skim = Join-Path $Repository 'packages/powershell/.config/powershell/20-skim.ps1'
    $Atuin = Join-Path $Repository 'packages/powershell/.config/powershell/25-atuin.ps1'
    . $Skim
    . $Atuin
    Assert-True ($script:KeyHandlers['Ctrl+r'].BriefDescription -eq 'AtuinSearch') 'Atuin must take Ctrl+R after skim'
    Assert-True ($script:KeyHandlers['Ctrl+t'].BriefDescription -eq 'SkimFiles') 'Skim must retain Ctrl+T'
    Assert-True (-not $script:KeyHandlers.ContainsKey('UpArrow')) 'Do not take over Up Arrow'
    Assert-True ($env:ATUIN_CONFIG_DIR -eq (Join-Path $HOME '.config/atuin')) 'Use the Stow-managed Atuin configuration'

    $env:ATUIN_CONFIG_DIR = Join-Path $Fixture 'explicit user override'
    . $Atuin
    Assert-True ($env:ATUIN_CONFIG_DIR -eq (Join-Path $Fixture 'explicit user override')) 'Respect an explicit Atuin configuration directory'

    $script:AtuinAvailable = $false
    $CallCount = $script:AtuinCalls.Count
    . $Skim
    . $Atuin
    Assert-True ($script:AtuinCalls.Count -eq $CallCount -and $script:KeyHandlers['Ctrl+r'].BriefDescription -eq 'SkimHistory') 'Missing Atuin must retain the skim fallback'
    $script:AtuinAvailable = $true
    $script:AtuinExit = 1
    . $Atuin 3>$null
    Assert-True ($script:KeyHandlers['Ctrl+r'].BriefDescription -eq 'SkimHistory') 'Failed Atuin init must retain the existing binding'
    $script:AtuinExit = 0

    $Config = Join-Path $Fixture 'AppData - fixture [test]/nushell/config.nu'
    New-Item -ItemType Directory -Path (Split-Path -Parent $Config) -Force | Out-Null
    Set-Content -LiteralPath $Config -Value '# synthetic existing user configuration'
    function powershell.exe {
        $global:LASTEXITCODE = 0
        return (Join-Path $HOME 'redirected/WindowsPowerShell/profile.ps1')
    }
    function Invoke-DotfilesNu {
        param([string] $MsysRoot, [hashtable] $Variables, [string[]] $Arguments)
        $script:DeployArguments = $Arguments
        $script:DeployVariables = $Variables
        $script:CapturedInit = if ($Variables.DOTFILES_NU_INIT_FILE) { Get-Content -LiteralPath $Variables.DOTFILES_NU_INIT_FILE -Raw } else { '' }
    }
    $script:AtuinAvailable = $false
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action install
    Assert-True ($script:DeployVariables.DOTFILES_SKIP_NU -eq '1' -and $script:NuCalls.Count -eq 0) 'Missing Atuin must skip only its integration'
    $script:AtuinAvailable = $true
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action install
    Assert-True ($script:CapturedInit -match 'synthetic Nu integration' -and $script:CapturedInit -match 'ATUIN_CONFIG_DIR') 'Generate integration with an explicit config-dir fallback'
    Assert-True ($script:DeployArguments[-1] -eq '--dry-run') 'Preview must be the default'
    Assert-True (-not (Test-Path -LiteralPath $script:Autoload)) 'Preview must never create active autoload paths'
    Assert-True (-not (Test-Path -LiteralPath $script:DeployVariables.DOTFILES_NU_INIT_FILE)) 'Temporary input must be cleaned'
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action install -Apply
    Assert-True ($script:DeployArguments[-1] -eq '--apply') 'Explicit apply must reach the shared engine'
    Assert-True ((Get-Content -LiteralPath $Config -Raw).Trim() -eq '# synthetic existing user configuration') 'Do not replace Nu config.nu'

    $script:NuExit = 1
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action install
    Assert-True ($script:DeployVariables.DOTFILES_SKIP_NU -eq '1') 'Failed Nu query must skip autoload'
    $script:NuExit = 0
    $script:AtuinExit = 1
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action install
    Assert-True ($script:DeployVariables.DOTFILES_SKIP_NU -eq '1') 'Failed Atuin init must skip autoload'
    $script:AtuinExit = 0

    $CallCount = $script:AtuinCalls.Count
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot 'synthetic' -Action uninstall -Apply
    Assert-True ($script:AtuinCalls.Count -eq $CallCount -and -not $script:DeployVariables.DOTFILES_NU_INIT_FILE) 'Uninstall must not regenerate integration or call Atuin'

    $Bootstrap = Get-Content -LiteralPath (Join-Path $Repository 'bootstrap.ps1') -Raw
    Assert-True ($Bootstrap -match 'Invoke-DotfilesDeployment' -and $Bootstrap -notmatch 'Install-AtuinNushellIntegration') 'Bootstrap must use shared deployment, not a second integration writer'
    Write-Output 'PASS: Atuin/skim bindings, fallback, config override, Nu query/generation, preview/apply/uninstall and failure handling'
} finally {
    Set-Variable -Name HOME -Value $SavedHome -Force
    $env:ATUIN_CONFIG_DIR = $SavedConfig
    if (Test-Path -LiteralPath $Fixture) { Remove-Item -LiteralPath $Fixture -Recurse -Force }
}
