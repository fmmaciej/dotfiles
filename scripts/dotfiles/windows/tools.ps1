# Give only the child process the MSYS2 utilities and native symlink policy.
function Invoke-DotfilesNu {
    param([string] $MsysRoot, [string[]] $Arguments, [hashtable] $Variables)
    $Start = [Diagnostics.ProcessStartInfo]::new()
    $Start.FileName = (Get-Command nu -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    $Start.UseShellExecute = $false
    foreach ($Argument in $Arguments) { $Start.ArgumentList.Add($Argument) }
    foreach ($Name in $Variables.Keys) {
        if ($null -eq $Variables[$Name]) { $null = $Start.Environment.Remove($Name) }
        else { $Start.Environment[$Name] = $Variables[$Name] }
    }
    $Start.Environment['MSYS'] = 'winsymlinks:nativestrict'
    $Start.Environment['MSYSTEM'] = 'MSYS'
    $Start.Environment['MSYS2_PATH_TYPE'] = 'strict'
    $Start.Environment['PATH'] = Join-Path $MsysRoot 'usr/bin'
    $Child = [Diagnostics.Process]::Start($Start)
    try {
        $Child.WaitForExit()
        if ($Child.ExitCode -ne 0) { throw "Dotfiles deployment failed ($($Child.ExitCode))." }
    } finally {
        $Child.Dispose()
    }
}
