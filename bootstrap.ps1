# Windows x64 bootstrap. Preview unless -Apply. Never install applications.
[CmdletBinding()]
param(
    [string] $RepositoryPath,
    [string] $Revision,
    [string] $MsysRoot = $env:DOTFILES_MSYS_ROOT,
    [switch] $Apply,
    [switch] $DryRun,
    [switch] $CheckTools,
    [switch] $Guide
)

function Show-DotfilesTools {
    param([string] $Root)
    $Missing = @()
    $Suggestions = @()
    $Packages = @{ sk = 'skim'; rg = 'ripgrep' }
    Write-Host "`nRequired:"
    foreach ($Name in 'git', 'pwsh', 'powershell.exe') {
        if (Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue) {
            Write-Host "  [OK]      $Name"
        } else {
            Write-Host "  [MISSING] $Name"
            $Missing += $Name
            if ($Name -ne 'powershell.exe') { $Suggestions += $Name }
        }
    }
    $Bash = Join-Path $Root 'usr/bin/bash.exe'
    if (Test-Path -LiteralPath $Bash -PathType Leaf) {
        Write-Host "  [OK]      MSYS2 ($Root)"
        $Probe = @'
export PATH=/usr/bin:/bin
failed=0
for name in bash perl cygpath stow python3; do
  if ! command -v "$name" >/dev/null ||
     { [[ $name == stow ]] && [[ $(stow --version) != *"GNU Stow"* ]]; } ||
     { [[ $name == python3 ]] && ! python3 -IB -c 'import sys,venv,ensurepip; sys.exit(sys.version_info < (3,11))' 2>/dev/null; }; then
    echo "  [MISSING] $name"
    failed=1
  else
    echo "  [OK]      $name"
  fi
done
exit "$failed"
'@
        & $Bash --noprofile --norc -c ($Probe.Replace("`r", '')) | Out-Host
        if ($LASTEXITCODE -ne 0) {
            $Missing += 'MSYS2 dependencies'
            Write-Host '  MSYS2: pacman -S --needed stow python python-pip'
            Write-Host '  Python 3.11+ with venv and ensurepip required.'
        }
    } else {
        Write-Host '  [MISSING] MSYS2 (specify -MsysRoot if installed elsewhere)'
        $Missing += 'msys2'
        $Suggestions += 'msys2'
    }
    $Groups = [ordered]@{
        Applications = @('psmux','vim','starship','yazi','atuin','sk','fd','rg','sd','bat','eza','zoxide')
        Optional = @('opencode','nu','wezterm','ffmpeg','ffprobe','7z','jq','pdftoppm')
    }
    foreach ($Group in $Groups.Keys) {
        Write-Host "`n${Group}:"
        foreach ($Name in $Groups[$Group]) {
            if (Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue) {
                Write-Host "  [OK]      $Name"
            } else {
                Write-Host "  [MISSING] $Name"
                if ($Group -eq 'Applications') {
                    if ($Packages.ContainsKey($Name)) { $Suggestions += $Packages[$Name] }
                    else { $Suggestions += $Name }
                }
            }
        }
    }
    if (-not (Get-Module -ListAvailable CompletionPredictor)) {
        Write-Host '  [MISSING] CompletionPredictor (PowerShell module)'
    }
    if ($Suggestions) { Write-Host "`nSuggested (optional): scoop install $($Suggestions -join ' ')" }
    return ($Missing.Count -eq 0)
}

function Show-DotfilesGuide {
    Write-Host "`nNext steps:`n  Restart shell:  pwsh"
    if (Get-Command vim -ErrorAction SilentlyContinue) { Write-Host '  Vim plugins:    vim +PlugInstall +qall' }
    if (Get-Command bat -ErrorAction SilentlyContinue) { Write-Host '  Bat theme:      bat cache --build' }
    if (Get-Command atuin -ErrorAction SilentlyContinue) { Write-Host '  Atuin:          Ctrl+R (local history by default)' }
    if (Get-Command psmux -ErrorAction SilentlyContinue) { Write-Host '  psmux plugins:  docs/packages/psmux.md' }
    Write-Host '  Check tools:    dot check-tools'
    Write-Host "`nDocumentation: docs/packages/bootstrap.md"
}

function Get-GitHubArchiveRevision {
    param([string] $Path)

    # GitHub ZIPs end with a 22-byte end-of-directory record and the full
    # commit SHA as a 40-byte comment. This also works in Windows PowerShell 5.1.
    $Stream = [IO.File]::OpenRead($Path)
    try {
        if ($Stream.Length -lt 62) { throw 'GitHub archive has no commit SHA.' }
        $null = $Stream.Seek(-62, [IO.SeekOrigin]::End)
        $Reader = New-Object IO.BinaryReader($Stream)
        $Tail = $Reader.ReadBytes(62)
    } finally {
        $Stream.Dispose()
    }
    $Commit = [Text.Encoding]::ASCII.GetString($Tail, 22, 40)
    if ([BitConverter]::ToUInt32($Tail, 0) -ne 0x06054b50 -or
        [BitConverter]::ToUInt16($Tail, 20) -ne 40 -or
        $Commit -cnotmatch '^[0-9a-f]{40}$') {
        throw 'GitHub archive has no valid commit SHA.'
    }
    return $Commit
}

$ErrorActionPreference = 'Stop'
if (@($Apply, $DryRun, $CheckTools, $Guide | Where-Object { $_ }).Count -gt 1) {
    [Console]::Error.WriteLine('Choose one of -Apply, -DryRun, -CheckTools or -Guide.')
    exit 2
}
if ($env:OS -ne 'Windows_NT') { throw 'This bootstrap is for native Windows, not macOS, Linux or WSL.' }
if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Run this bootstrap in a 64-bit PowerShell on Windows x64.'
}
$Identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$Principal = New-Object Security.Principal.WindowsPrincipal($Identity)
if ($Principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Use a regular, non-administrator PowerShell.'
}
if (-not $RepositoryPath) {
    $RepositoryPath = if ($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.git'))) {
        $PSScriptRoot
    } else { Join-Path $HOME '.dotfiles' }
}
$RepositoryPath = [System.IO.Path]::GetFullPath($RepositoryPath)
if (-not $MsysRoot) {
    $ScoopRoot = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $HOME 'scoop' }
    $MsysRoot = Join-Path $ScoopRoot 'apps/msys2/current'
    if (-not (Test-Path -LiteralPath $MsysRoot)) { $MsysRoot = 'C:\msys64' }
}
Write-Host "Dotfiles - Windows`nProfile: windows`nRepository: $RepositoryPath"
if ($Guide) { Show-DotfilesGuide; return }
if (-not (Show-DotfilesTools -Root $MsysRoot)) { throw 'Missing setup dependencies.' }
if ($CheckTools) { return }
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Run bootstrap.ps1 in PowerShell 7 (pwsh).' }
if ($Revision -and $Revision -cnotmatch '^[0-9a-f]{40}$') { throw 'Expected a full Git commit SHA.' }
if (-not $Apply -and -not (Test-Path -LiteralPath $RepositoryPath)) {
    Write-Host 'Preview only. -Apply clones dotfiles-next, prepares .venv and checks conflicts before linking.'
    return
}
if ((Test-Path -LiteralPath $RepositoryPath) -and
    -not (Test-Path -LiteralPath (Join-Path $RepositoryPath '.git'))) {
    throw "Existing path is not a normal checkout/worktree: $RepositoryPath. Migrate a bare repo separately; nothing will be overwritten."
}

[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$DownloadRoot = $null
try {
    $Source = $PSScriptRoot
    if ($Source -and -not (Test-Path -LiteralPath (Join-Path $Source '.git'))) {
        $Source = $null
    }
    if (-not $Source -and -not $Apply) {
        Write-Host 'Preview only. Run bootstrap.ps1 from the checkout for a full preview.'
        return
    }
    if (-not $Source) {
        # Pin the standalone helper bundle and the checkout to the same revision.
        if ($Revision -and $Revision -cnotmatch '^[0-9a-f]{40}$') { throw 'Expected a full Git commit SHA.' }
        $ArchiveRef = 'refs/heads/dotfiles-next'
        $ArchiveDirectory = 'dotfiles-dotfiles-next'
        if ($Revision) {
            $ArchiveRef = $Revision
            $ArchiveDirectory = "dotfiles-$Revision"
        }
        $DownloadRoot = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-bootstrap-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $DownloadRoot | Out-Null
        $Archive = Join-Path $DownloadRoot 'dotfiles.zip'
        Invoke-WebRequest "https://github.com/fmmaciej/dotfiles/archive/$ArchiveRef.zip" -UseBasicParsing -OutFile $Archive
        $ArchiveRevision = Get-GitHubArchiveRevision -Path $Archive
        if ($Revision -and $Revision -cne $ArchiveRevision) { throw 'GitHub archive revision does not match the requested commit.' }
        $Revision = $ArchiveRevision
        Expand-Archive -LiteralPath $Archive -DestinationPath $DownloadRoot
        $Source = Join-Path $DownloadRoot $ArchiveDirectory
        foreach ($Relative in @('bootstrap.ps1', 'scripts/dotfiles/windows/tools.ps1', 'scripts/dotfiles/windows/bootstrap.ps1', 'scripts/dotfiles/windows/deploy.ps1')) {
            if (-not (Test-Path -LiteralPath (Join-Path $Source $Relative) -PathType Leaf)) {
                throw "GitHub archive is missing $Relative."
            }
        }
    }

    . (Join-Path $Source 'scripts/dotfiles/windows/bootstrap.ps1')
    $Repository = Ensure-DotfilesCheckout -Path $RepositoryPath -Revision $Revision -Apply:$Apply
    . (Join-Path $Source 'scripts/dotfiles/windows/tools.ps1')
    . (Join-Path $Source 'scripts/dotfiles/windows/deploy.ps1')
    Assert-DotfilesHost
    if ($Apply) {
        Assert-NativeSymlinks
        Ensure-Renderer -Repository $Repository -MsysRoot $MsysRoot
    } elseif (-not (Test-Path -LiteralPath (Join-Path $Repository '.venv/pyvenv.cfg'))) {
        Write-Host 'Preview only. -Apply prepares .venv and checks conflicts before linking.'
        return
    }
    Invoke-DotfilesDeployment -Repository $Repository -MsysRoot $MsysRoot -Action install -Apply:$Apply -Summary
    if ($Apply) { Show-DotfilesGuide; Write-Host "`nDone." }
} finally {
    # Only the exact disposable directory created by this invocation is removed.
    if ($DownloadRoot -and (Test-Path -LiteralPath $DownloadRoot)) {
        Remove-Item -LiteralPath $DownloadRoot -Recurse -Force
    }
}
