# Local history and completion predictions; skim keeps Ctrl+R and Ctrl+T.
if (-not (Get-Module -ListAvailable PSReadLine)) { return }
Import-Module PSReadLine

$DotfilesPredictionSource = 'History'
if (Get-Module -ListAvailable CompletionPredictor) {
    Import-Module CompletionPredictor
    $DotfilesPredictionSource = 'HistoryAndPlugin'
}

Set-PSReadLineOption -EditMode Vi
Set-PSReadLineOption -PredictionSource $DotfilesPredictionSource -PredictionViewStyle ListView
Set-PSReadLineKeyHandler -Chord Tab -Function MenuComplete
Set-PSReadLineKeyHandler -Chord RightArrow -Function ForwardChar
Set-PSReadLineKeyHandler -ViMode Command -Chord Ctrl+r -Function Redo

& {
    $Palette = Join-Path $PSScriptRoot 'psreadline.colors.json'
    if (-not (Test-Path -LiteralPath $Palette -PathType Leaf)) { return }
    try {
        $Colors = Get-Content -LiteralPath $Palette -Raw -ErrorAction Stop |
            ConvertFrom-Json -AsHashtable -ErrorAction Stop
        Set-PSReadLineOption -Colors $Colors -ErrorAction Stop
    } catch {
        Write-Warning "Could not apply PSReadLine colors: $_"
    }
}
