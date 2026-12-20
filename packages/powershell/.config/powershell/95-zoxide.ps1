# zoxide wraps the active prompt, so initialize it after Starship, once.
if (-not (Get-Command zoxide -ErrorAction SilentlyContinue)) { return }
if (-not $global:DotfilesZoxideLoaded) {
    $ZoxideInit = & zoxide init powershell --no-cmd
    if ($LASTEXITCODE -ne 0 -or -not $ZoxideInit) {
        Write-Warning 'zoxide initialization failed.'
        return
    }
    $ZoxideInit | Out-String | Invoke-Expression
    $global:DotfilesZoxideLoaded = $true
}

Set-Alias -Name z -Value __zoxide_z -Scope Global -Force

# The upstream interactive query starts fzf. Keep zoxide's ranking with skim.
function global:zi {
    # Both programs exchange UTF-8 even on a legacy Windows console code page.
    $PreviousEncoding = [Console]::OutputEncoding
    try {
        $OutputEncoding = [Text.UTF8Encoding]::new($false)
        [Console]::OutputEncoding = $OutputEncoding
        $Candidates = & zoxide query --list '--' @args
        if ($LASTEXITCODE -ne 0 -or -not $Candidates) { return }
        $Directory = $Candidates | & sk --no-sort --prompt 'directory> '
        if ($LASTEXITCODE -eq 0 -and $Directory -is [string] -and $Directory) {
            Set-Location -LiteralPath $Directory
        }
    } finally {
        [Console]::OutputEncoding = $PreviousEncoding
    }
}
