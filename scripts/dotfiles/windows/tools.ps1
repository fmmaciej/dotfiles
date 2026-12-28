function Invoke-Msys {
    param([string] $MsysRoot, [string] $Command, [string[]] $Arguments = @())
    $SavedMsys = $env:MSYS
    $SavedSystem = $env:MSYSTEM
    $SavedPathType = $env:MSYS2_PATH_TYPE
    try {
        $env:MSYS = 'winsymlinks:nativestrict'
        $env:MSYSTEM = 'MSYS'
        $env:MSYS2_PATH_TYPE = 'strict'
        $IsolatedCommand = 'export PATH=/usr/bin:/bin' + "`n" + $Command.Replace("`r", '')
        & (Join-Path $MsysRoot 'usr/bin/bash.exe') --noprofile --norc -c $IsolatedCommand dotfiles @Arguments
        if ($LASTEXITCODE -ne 0) { throw 'MSYS2 command failed. Resolve its error before rerunning bootstrap.' }
    } finally {
        $env:MSYS = $SavedMsys
        $env:MSYSTEM = $SavedSystem
        $env:MSYS2_PATH_TYPE = $SavedPathType
    }
}

function Ensure-Renderer {
    param([string] $Repository, [string] $MsysRoot)
    $Setup = @'
set -euo pipefail
repo="$(cygpath -u "$1")"
venv="$repo/.venv"
if [[ -L $venv || ( -e $venv && ! -f $venv/pyvenv.cfg ) ]]; then
    echo "Invalid or redirected environment: $venv" >&2
    exit 1
fi
if [[ ! -d $venv ]]; then python3 -IB -m venv "$venv"; fi
"$venv/bin/python" -IB -c 'import sys,pathlib; sys.exit(sys.version_info < (3,11) or sys.prefix == sys.base_prefix or not pathlib.Path(sys.prefix).samefile(sys.argv[1]))' "$venv"
"$venv/bin/python" -IB -m pip --isolated --disable-pip-version-check --require-virtualenv install --quiet -r "$repo/scripts/dotfiles/core/requirements-render.txt"
'@
    Invoke-Msys -MsysRoot $MsysRoot -Command $Setup -Arguments @($Repository)
}
