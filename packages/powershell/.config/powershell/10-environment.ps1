$env:EDITOR = 'vim'
$env:TERMINAL = 'wezterm'
$env:STARSHIP_CONFIG = Join-Path $HOME '.config/starship.toml'
$env:YAZI_CONFIG_HOME = Join-Path $HOME '.config/yazi'

& {
    $EzaDir = Join-Path $HOME '.config/eza'
    if ($null -eq $env:EZA_CONFIG_DIR -and (Test-Path -LiteralPath "$EzaDir/theme.yml" -PathType Leaf)) {
        $env:EZA_CONFIG_DIR = $EzaDir
    }

    foreach ($Name in 'BAT_THEME', 'BAT_THEME_LIGHT', 'BAT_THEME_DARK', 'BAT_CONFIG_PATH', 'BAT_CONFIG_DIR', 'BAT_CACHE_PATH') {
        if (Test-Path -LiteralPath "Env:$Name") { return }
    }
    $BatDir = Join-Path $HOME '.config/bat'
    $Theme = Join-Path $BatDir 'themes/Dotfiles.tmTheme'
    if (-not (Test-Path -LiteralPath $Theme -PathType Leaf) -or (Test-Path -LiteralPath "$BatDir/config")) { return }
    $CacheRoot = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME '.cache' }
    $env:BAT_CONFIG_DIR = $BatDir
    $env:BAT_CACHE_PATH = Join-Path $CacheRoot 'dotfiles/bat'
    $env:BAT_THEME = 'ansi'
    $Cache = Join-Path $env:BAT_CACHE_PATH 'themes.bin'
    if ((Test-Path -LiteralPath "$env:BAT_CACHE_PATH/syntaxes.bin" -PathType Leaf) -and
        [IO.File]::GetLastWriteTimeUtc($Cache) -gt [IO.File]::GetLastWriteTimeUtc($Theme)) {
        $env:BAT_THEME = 'Dotfiles'
    }
}

# Scoop Git ships file.exe without exposing it as a native command shim.
if (-not $env:YAZI_FILE_ONE -and (Get-Command scoop -ErrorAction SilentlyContinue)) {
    $GitPrefix = & scoop prefix git 2>$null
    if ($LASTEXITCODE -eq 0 -and $GitPrefix) {
        $FileOne = Join-Path ($GitPrefix | Select-Object -Last 1) 'usr/bin/file.exe'
        if (Test-Path -LiteralPath $FileOne) { $env:YAZI_FILE_ONE = $FileOne }
    }
}
