# Read the shared Navi sheets as text. Never evaluate snippets or $ providers.
function global:cheats {
    $Query = switch ($args) {
        '--print' { continue }
        '--query' { continue }
        '-q' { continue }
        default { $_ }
    }
    $Directory = Join-Path $HOME '.config/navi/cheats'
    $Commands = [Collections.Generic.List[string]]::new()
    $Choices = foreach ($Sheet in Get-ChildItem -LiteralPath $Directory -Filter '*.cheat' -File) {
        $Tags = $Sheet.BaseName
        $Text = Get-Content -LiteralPath $Sheet.FullName -Raw -Encoding utf8
        foreach ($Block in ($Text -split '(?m)^(?=[%#$] )')) {
            if ($Block.StartsWith('% ')) { $Tags = $Block.Substring(2).Trim() }
            if ($Block -notmatch '(?s)^# ([^\r\n]+)\r?\n(.+)$') { continue }
            $Command = $Matches[2].TrimEnd()
            if (-not $Command) { continue }
            '{0}  [{1}] {2}  {3}' -f $Commands.Count, $Tags, $Matches[1], ($Command -replace '\r?\n', ' ')
            $Commands.Add($Command)
        }
    }
    if (-not $Commands.Count) { return }
    $Selected = $Choices | & sk --delimiter '  ' --with-nth '2..' --prompt 'cheats> ' "--query=$($Query -join ' ')"
    if ($LASTEXITCODE -eq 0 -and $Selected -is [string] -and $Selected -match '^(\d+)  ') {
        $Commands[[int]$Matches[1]]
    }
}
