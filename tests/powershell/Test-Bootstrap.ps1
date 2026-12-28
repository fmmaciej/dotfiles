# Development-only mocked checks. Does not install tools, access the network,
# load the user's profile, or deploy to the real HOME. Not a health checker.
$ErrorActionPreference = 'Stop'
$Repository = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
. (Join-Path $Repository 'scripts/dotfiles/windows/tools.ps1')
. (Join-Path $Repository 'scripts/dotfiles/windows/bootstrap.ps1')
. (Join-Path $Repository 'scripts/dotfiles/windows/deploy.ps1')

function Assert-True {
    param([bool] $Condition, [string] $Message)
    if (-not $Condition) { throw $Message }
}

$Fixture = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-bootstrap-test-' + [guid]::NewGuid().ToString('N'))
$OriginalHome = $HOME
$OriginalProfile = $PROFILE
$OriginalScoop = $env:SCOOP
$OriginalPath = $env:PATH
$OriginalThemeBg = $env:THEME_BG
$OriginalThemeAccent = $env:THEME_ACCENT
$OriginalPsmuxSession = $env:PSMUX_TARGET_SESSION
$OriginalLocation = Get-Location
$script:GitCalls = [Collections.Generic.List[string]]::new()
$global:DotfilesTestThemeOptions = @{}
try {
    New-Item -ItemType Directory -Path $Fixture | Out-Null
    Set-Variable -Name HOME -Value (Join-Path $Fixture 'home with spaces') -Force
    $PROFILE = [pscustomobject]@{
        CurrentUserAllHosts = Join-Path $HOME 'OneDrive - pwsh fixture/Documents/PowerShell/profile.ps1'
    }
    $env:SCOOP = Join-Path $Fixture 'scoop with spaces'
    New-Item -ItemType Directory -Path $HOME, $env:SCOOP | Out-Null

    function global:scoop { throw 'Scoop must never run during setup' }

    $Checkout = Join-Path $Fixture 'checkout with spaces'
    New-Item -ItemType Directory -Path (Join-Path $Checkout '.git') -Force | Out-Null
    foreach ($Relative in @('bootstrap.ps1', 'scripts/dotfiles/windows/tools.ps1', 'scripts/dotfiles/windows/bootstrap.ps1',
                            'scripts/dotfiles/core/main.nu', 'packages/psmux/.tmux.conf')) {
        $File = Join-Path $Checkout $Relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $File) -Force | Out-Null
        Set-Content -LiteralPath $File -Value '# synthetic'
    }
    Copy-Item -LiteralPath (Join-Path $Repository 'scripts/dotfiles/windows/deploy.ps1') -Destination (Join-Path $Checkout 'scripts/dotfiles/windows/deploy.ps1')
    $script:FakeTop = $Checkout
    $script:FakeOrigin = 'https://github.com/fmmaciej/dotfiles.git'
    $script:FakeHead = 'a' * 40
    function global:git {
        $script:GitCalls.Add($args -join ' ')
        $global:LASTEXITCODE = 0
        if ($args[0] -ne '-C') { throw 'Unexpected mutating Git invocation' }
        if ($args[2] -eq 'symbolic-ref') { return 'dotfiles-next' }
        if ($args[2] -notin @('rev-parse', 'remote')) { throw 'Unexpected mutating Git command' }
        if ($args[2] -eq 'remote') { return $script:FakeOrigin }
        if ($args[3] -eq 'HEAD') { return $script:FakeHead }
        return $script:FakeTop
    }
    $Result = Ensure-DotfilesCheckout -Path $Checkout -Revision $script:FakeHead
    Assert-True ($Result -eq $Checkout) 'Existing checkout was not preserved'
    $Rejected = $false
    try { Ensure-DotfilesCheckout -Path $Checkout -Revision ('b' * 40) } catch { $Rejected = $true }
    Assert-True $Rejected 'Revision mismatch must stop without resetting the checkout'
    foreach ($Origin in @(
        'https://github.com/fmmaciej/dotfiles.git',
        'https://github.com/fmmaciej/dotfiles',
        'https://github.com:443/fmmaciej/dotfiles.git/',
        'git@github.com:fmmaciej/dotfiles.git',
        'git@github.com:fmmaciej/dotfiles',
        'ssh://git@github.com/fmmaciej/dotfiles.git',
        'ssh://git@github.com:22/fmmaciej/dotfiles',
        'https://GITHUB.COM/FMMACIEJ/DOTFILES.git'
    )) {
        $script:FakeOrigin = $Origin
        $Result = Ensure-DotfilesCheckout -Path $Checkout
        Assert-True ($Result -eq $Checkout) "Valid origin was rejected: $Origin"
    }
    foreach ($Origin in @(
        'https://github.com/other/repo.git',
        'https://notgithub.com/fmmaciej/dotfiles.git',
        'https://github.com.example.org/fmmaciej/dotfiles.git',
        'git@notgithub.com:fmmaciej/dotfiles.git',
        'ssh://git@notgithub.com/fmmaciej/dotfiles.git',
        'https://github.com@example.org/fmmaciej/dotfiles.git',
        'https://example.org/github.com/fmmaciej/dotfiles.git',
        'https://github.com/fmmaciej/other.git',
        'https://github.com/fmmaciej/dotfiles.git.extra',
        'https://github.com/fmmaciej/dotfiles.git?extra',
        'https://github.com/fmmaciej/dotfiles.git#extra',
        'http://github.com/fmmaciej/dotfiles.git',
        'https://github.com:444/fmmaciej/dotfiles.git',
        'prefix https://github.com/fmmaciej/dotfiles.git',
        "https://github.com/fmmaciej/dotfiles.git`n"
    )) {
        $script:FakeOrigin = $Origin
        $Rejected = $false
        try { Ensure-DotfilesCheckout -Path $Checkout } catch {
            $Rejected = $_.Exception.Message -like 'Existing checkout has a different origin*'
        }
        Assert-True $Rejected "Foreign or malformed origin must be rejected: $Origin"
    }

    # Capture the deployment command rather than invoking MSYS2 or Stow.
    function Invoke-DotfilesNu {
        param([string] $MsysRoot, [hashtable] $Variables, [string[]] $Arguments)
        $script:DeployCommand = $Variables
        $script:DeployArguments = $Arguments
    }
    $script:WindowsProfileExit = 0
    function global:powershell.exe {
        Assert-True ($args -contains '-NoProfile' -and $args[-1] -eq '$PROFILE.CurrentUserAllHosts') 'Query Windows PowerShell without loading any real profile'
        $global:LASTEXITCODE = $script:WindowsProfileExit
        if ($script:WindowsProfileExit -ne 0) { return }
        return (Join-Path $HOME 'OneDrive - fixture/Documents/WindowsPowerShell/profile.ps1')
    }
    function nu { $global:LASTEXITCODE = 0; return (Join-Path $HOME 'Nu Data/vendor/autoload') }
    function atuin { $global:LASTEXITCODE = 0; return '# synthetic Nu init' }
    Invoke-DotfilesDeployment -Repository $Checkout -MsysRoot 'synthetic' -Action install -Apply -Summary
    Assert-True ($script:DeployArguments[2] -eq (Join-Path $Checkout 'scripts/dotfiles/core/main.nu') -and $script:DeployCommand.HOME -eq $HOME) 'Nu paths were changed/split'
    Assert-True ($script:DeployCommand.DOTFILES_PWSH_TARGET -eq (Split-Path -Parent $PROFILE.CurrentUserAllHosts)) 'PowerShell 7 must use its actual PROFILE directory'
    Assert-True ($script:DeployCommand.DOTFILES_WINPS_TARGET -eq (Join-Path $HOME 'OneDrive - fixture/Documents/WindowsPowerShell')) 'Windows PowerShell must use its own PROFILE directory, preserving spaces'
    Assert-True (($script:DeployArguments[3..7] -join ' ') -eq 'install --profile windows --apply --summary') 'Use the shared Nu deployment engine'
    $script:DeployCommand = $null
    $script:WindowsProfileExit = 1
    $Rejected = $false
    try { Invoke-DotfilesDeployment -Repository $Checkout -MsysRoot 'synthetic' -Action install } catch {
        $Rejected = $_.Exception.Message -eq 'Could not determine the Windows PowerShell profile path from $PROFILE.'
    }
    Assert-True ($Rejected -and $null -eq $script:DeployCommand) 'A failed PROFILE query must stop before Stow runs'
    $script:WindowsProfileExit = 0

    foreach ($Name in @('ppm', 'psmux-logging')) {
        $Directory = Join-Path $HOME ".psmux/plugins/$Name"
        New-Item -ItemType Directory -Path $Directory -Force | Out-Null
        Set-Content -LiteralPath (Join-Path $Directory "$Name.ps1") -Value '# synthetic - never run'
    }
    # Existing plugins take the no-network path and must remain byte-for-byte.
    Install-PsmuxPlugins
    foreach ($Name in @('vim-airline', 'vim-airline-themes', 'vim-code-dark', 'vim-surround', 'nerdtree')) {
        New-Item -ItemType Directory -Path (Join-Path $HOME "vimfiles/plugged/$Name/.git") -Force | Out-Null
    }
    function global:vim { throw 'Existing plugins must not trigger Vim or network access' }
    Install-VimPlugins

    # Only synthetic modules are sourced; the real profile/history is never read.
    $ModuleDirectory = Join-Path $HOME '.config/powershell'
    New-Item -ItemType Directory -Path $ModuleDirectory -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $ModuleDirectory '20-second.ps1') -Value '$global:DotfilesTestLoaded += "20"'
    Set-Content -LiteralPath (Join-Path $ModuleDirectory '10-first.ps1') -Value '$global:DotfilesTestLoaded += "10"'
    Set-Content -LiteralPath (Join-Path $ModuleDirectory 'unmanaged.ps1') -Value 'throw "Unnumbered local file must not run"'
    $global:DotfilesTestLoaded = @()
    . (Join-Path $Repository 'packages/powershell/.config/powershell/profile.ps1')
    . (Join-Path $Repository 'packages/powershell/.config/powershell/profile.ps1')
    Assert-True (($global:DotfilesTestLoaded -join ',') -eq '10,20') 'Loader must use numbered order exactly once'

    $global:DotfilesTestYaziDirectory = Join-Path $Fixture 'chosen directory with spaces'
    New-Item -ItemType Directory -Path $global:DotfilesTestYaziDirectory | Out-Null
    function global:yazi {
        $global:LASTEXITCODE = if ($args[0] -eq 'cancel') { 130 } else { 0 }
        $Position = [array]::IndexOf($args, '--cwd-file')
        [IO.File]::WriteAllText($args[$Position + 1], $global:DotfilesTestYaziDirectory + "`n")
    }
    . (Join-Path $Repository 'packages/powershell/.config/powershell/40-aliases.ps1')
    y cancel
    Assert-True ((Get-Location).Path -eq $OriginalLocation.Path) 'Failed Yazi must ignore a stale selection'
    y 'synthetic input with spaces'
    Assert-True ((Get-Location).Path -eq $global:DotfilesTestYaziDirectory) 'y did not keep the chosen directory'
    Set-Location -LiteralPath $OriginalLocation.Path

    function global:psmux {
        Assert-True ($args[0] -eq '-t' -and $args[1] -eq '=theme-fixture') 'Theme must pin the exact originating session'
        Assert-True ($args[2] -eq 'set-option') 'Unexpected psmux command in palette adapter'
        $global:DotfilesTestThemeOptions[$args[4]] = $args[5]
        $global:LASTEXITCODE = 0
    }
    $env:PSMUX_TARGET_SESSION = 'theme-fixture'
    $env:THEME_BG = '#010101'
    $env:THEME_ACCENT = '#020202'
    $Theme = Join-Path $Repository 'packages/psmux/.tmux/themes/vscode-dark-modern/colors.ps1'
    $ThemeDirectory = Join-Path $HOME '.config/dotfiles'
    New-Item -ItemType Directory -Path $ThemeDirectory -Force | Out-Null
    $ThemeFile = Join-Path $ThemeDirectory 'colors.json'
    $Colors = '{"bg":"#123456","fg":"#d4d4d4","accent":"#007acc","dimfg":"#858585","border":"#3c3c3c","surface":"#252526","active_fg":"#ffffff"}'
    Set-Content -LiteralPath $ThemeFile -Value $Colors
    & $Theme
    Assert-True ($global:DotfilesTestThemeOptions['status-style'] -eq 'fg=#d4d4d4,bg=#123456') 'Theme must read shared colors, not the terminal environment'
    Assert-True ($global:DotfilesTestThemeOptions['pane-active-border-style'] -eq 'fg=#007acc') 'Theme lost the shared accent'
    $global:DotfilesTestThemeOptions.Clear()
    Set-Content -LiteralPath $ThemeFile -Value $Colors.Replace('#007acc', 'invalid')
    $Rejected = $false
    try { & $Theme } catch { $Rejected = $_.Exception.Message -like '*invalid color*' }
    Assert-True ($Rejected -and $global:DotfilesTestThemeOptions.Count -eq 0) 'Invalid colors must fail before applying any options'

    # Run the standalone report against synthetic commands, not the native host.
    $Tokens = $null
    $Errors = $null
    $Ast = [Management.Automation.Language.Parser]::ParseFile(
        (Join-Path $Repository 'bootstrap.ps1'), [ref] $Tokens, [ref] $Errors)
    $Report = $Ast.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and
        $n.Name -eq 'Show-DotfilesTools'}, $true)
    . ([scriptblock]::Create($Report.Extent.Text))
    function nu { $global:LASTEXITCODE = 0; '0.118.0' }
    function global:Get-Command {
        param([string] $Name, [object] $CommandType, [object] $ErrorAction)
        if ($Name -in 'pwsh','powershell.exe','git','nu' -and $Name -ne $global:DotfilesTestMissingCommand) {
            [pscustomobject]@{ Name = $Name }
        }
    }
    $Msys = Join-Path $Fixture 'mock MSYS'
    Assert-True (-not (Show-DotfilesTools $Msys 6>$null)) 'Missing MSYS must block setup'
    New-Item -ItemType Directory -Path (Join-Path $Msys 'usr/bin') -Force | Out-Null
    # Use a fixture script in place of the executable for cross-platform testing.
    $Script = Join-Path $Msys 'usr/bin/bash.ps1'
    Set-Content -LiteralPath $Script -Value '$global:LASTEXITCODE = 0'
    . ([scriptblock]::Create($Report.Extent.Text.Replace('bash.exe','bash.ps1')))
    $Output = @(Show-DotfilesTools $Msys 6>&1)
    Assert-True ($Output[-1] -eq $true -and ($Output -match 'scoop install .*skim')) 'Missing apps should only suggest installation'
    Assert-True (($Output -match 'MISSING.*opencode') -and ($Output -match 'OK.*nu')) 'Report required Nu and optional OpenCode'
    $global:DotfilesTestMissingCommand = 'nu'
    Assert-True (-not (Show-DotfilesTools $Msys 6>$null)) 'Missing Nu must block setup'
    $global:DotfilesTestMissingCommand = 'git'
    Assert-True (-not (Show-DotfilesTools $Msys 6>$null)) 'Missing Git must block setup'
    Write-Output 'PASS: checkout guards, deployment, plugins, loader, Yazi, shared palette and standalone report'
} finally {
    Set-Location -LiteralPath $OriginalLocation.Path
    Set-Variable -Name HOME -Value $OriginalHome -Force
    $PROFILE = $OriginalProfile
    $env:SCOOP = $OriginalScoop
    $env:PATH = $OriginalPath
    $env:THEME_BG = $OriginalThemeBg
    $env:THEME_ACCENT = $OriginalThemeAccent
    $env:PSMUX_TARGET_SESSION = $OriginalPsmuxSession
    Remove-Variable -Scope Global -Name DotfilesTestThemeOptions, DotfilesTestMissingCommand, DotfilesTestLoaded, DotfilesTestYaziDirectory, DotfilesProfileLoaded -ErrorAction SilentlyContinue
    foreach ($Name in @('scoop', 'git', 'vim', 'yazi', 'psmux', 'Get-Command', 'powershell.exe')) {
        Remove-Item -LiteralPath "Function:global:$Name" -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $Fixture) { Remove-Item -LiteralPath $Fixture -Recurse -Force }
}
