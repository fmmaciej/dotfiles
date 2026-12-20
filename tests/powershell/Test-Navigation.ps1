# Run in a fresh pwsh -NoProfile. No real history, tools or user profiles.
$ErrorActionPreference = 'Stop'
$Repository = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Fixture = Join-Path ([IO.Path]::GetTempPath()) ('navigation-' + [guid]::NewGuid().ToString('N'))
$Start = Get-Location
$OriginalHome = $HOME
$OriginalEncoding = [Console]::OutputEncoding
try {
    Set-Variable HOME (Join-Path $Fixture 'home with spaces') -Force
    $Modules = Join-Path $HOME '.config/powershell'
    $Sheets = Join-Path $HOME '.config/navi/cheats'
    $Destination = Join-Path $HOME 'Łódź [test]'
    New-Item -ItemType Directory -Path $Modules, $Sheets, $Destination -Force | Out-Null
    foreach ($Name in '40-aliases.ps1', '45-cheats.ps1', '95-zoxide.ps1') {
        Copy-Item -LiteralPath (Join-Path $Repository "packages/powershell/.config/powershell/$Name") -Destination $Modules
    }
    Set-Content -LiteralPath (Join-Path $Modules '50-dotfiles.ps1') -Value '# tested by Test-Dotfiles'
    Copy-Item -LiteralPath (Join-Path $Repository 'packages/navi/.config/navi/cheats/docker.cheat') -Destination $Sheets
    Set-Content -LiteralPath (Join-Path $Sheets 'example.cheat') -Value @'
% sample
# Print only
throw 'never run'
second line <value>

$ value: throw 'never expand'
'@
    $script:Inits = 0
    function zoxide {
        $global:LASTEXITCODE = 0
        if ($args[0] -eq 'init') {
            if (($args -join ' ') -ne 'init powershell --no-cmd') { throw 'Unexpected initialization' }
            $script:Inits++
            return 'function global:__zoxide_z { Set-Location -LiteralPath $args[0] }'
        }
        if (($args -join '|') -ne 'query|--list|--|two words') { throw 'Use ranked query, preserving arguments' }
        if ([Console]::OutputEncoding.CodePage -ne 65001) { throw 'Read zoxide output as UTF-8' }
        $Destination
        $HOME
    }
    function sk {
        $Rows = @($input)
        if ($args -contains '--no-sort' -and
            ([Console]::OutputEncoding.CodePage -ne 65001 -or $OutputEncoding.CodePage -ne 65001)) {
            throw 'Pass UTF-8 paths both ways through skim'
        }
        $global:LASTEXITCODE = 0
        if ($Cancel) { $global:LASTEXITCODE = 130; return $Rows[0] }
        if ($args -contains '--no-sort') { return $Rows[0] }
        if ($args -contains '--query=docker') { return $Rows -match 'List running containers' }
        if ($args -contains '--query=print only') { return $Rows -match 'Print only' }
        throw 'Unexpected picker query'
    }
    . (Join-Path $Modules '40-aliases.ps1')
    rc
    rc
    if ($script:Inits -ne 1) { throw 'Reload duplicated the prompt hook' }
    z $HOME
    if ($PWD.Path -ne $HOME) { throw 'z did not invoke the native jump' }
    [Console]::OutputEncoding = [Text.Encoding]::GetEncoding(852)
    $OutputEncoding = [Text.Encoding]::ASCII
    $Cancel = $true
    zi 'two words'
    if ([Console]::OutputEncoding.CodePage -ne 852) { throw 'Cancellation leaked console encoding' }
    if ($PWD.Path -ne $HOME -or (cheats)) { throw 'Cancelled picker must not move or print' }
    $Cancel = $false
    zi 'two words'
    if ([Console]::OutputEncoding.CodePage -ne 852 -or $OutputEncoding.CodePage -ne 20127) {
        throw 'zi changed the caller encoding'
    }
    if ($PWD.Path -ne $Destination) { throw 'zi must preserve ranking and literal paths' }
    if ((cheats --print --query docker) -ne 'docker ps') { throw 'Shared sheet lookup failed' }
    if (((cheats print only) -replace "`r", '') -ne "throw 'never run'`nsecond line <value>") {
        throw 'Print the complete snippet without executing commands or expanding variables'
    }
    'PASS: rc, zoxide, skim, cancellation, literal paths and shared cheatsheet previews'
} finally {
    [Console]::OutputEncoding = $OriginalEncoding
    Set-Location -LiteralPath $Start.Path
    Set-Variable HOME $OriginalHome -Force
    if (Test-Path -LiteralPath $Fixture) { Remove-Item -LiteralPath $Fixture -Recurse -Force }
}
