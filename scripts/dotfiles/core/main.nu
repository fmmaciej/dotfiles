use deploy.nu deploy-profile
use wsl.nu integrate
use flyline.nu install-flyline

def invalid [message] {
    print -e $'dotfiles: ($message)'
    exit 2
}

# Parse literal argv: unknown switches and partial names must never enable writes.
def --wrapped main [command: string, ...args: string] {
    let adapter = $env.DOTFILES_WINDOWS_ADAPTER? == 'msys2'
    let profiles = if $adapter { [windows] } else { [linux mac wsl] }
    let extra = match $command {
        install => { ['--summary'] }
        uninstall => { [] }
        install-flyline => { ['--archive'] }
        integrate-wsl => { ['--config-only' '--check-host'] }
        _ => { invalid $'Unknown command: ($command)' }
    }
    let options = ['--profile' '--apply' '--dry-run' ...$extra]
    mut flags = {}
    mut tail = $args
    while ($tail | is-not-empty) {
        let flag = $tail.0
        $tail = ($tail | skip 1)
        if $flag in [-h --help] {
            let suffix = match $command {
                install => { ' [--summary]' }
                install-flyline => { ' [--archive FILE]' }
                integrate-wsl => { ' [--config-only]' }
                _ => { '' }
            }
            print $'Usage: ($command) --profile NAME [--dry-run | --apply]($suffix)'
            if $command == integrate-wsl { print '       integrate-wsl --profile wsl --check-host NAME' }
            print 'Preview by default. Only --apply makes changes.'
            return
        }
        if $flag not-in $options or $flag in ($flags | columns) { invalid $'Unexpected option: ($flag)' }
        if $flag in ['--profile' '--archive' '--check-host'] {
            if ($tail | is-empty) or ($tail.0 | str starts-with '-') { invalid $'Expected value for ($flag)' }
            $flags = ($flags | insert $flag $tail.0)
            $tail = ($tail | skip 1)
        } else { $flags = ($flags | insert $flag true) }
    }
    let keys = ($flags | columns)
    let profile = ($flags | get -o -- '--profile' | default '')
    if $profile not-in $profiles { invalid $'Invalid --profile ($profile); expected ($profiles | str join ", ")' }
    let apply = '--apply' in $keys
    if $apply and '--dry-run' in $keys { invalid 'Choose --dry-run or --apply.' }
    try {
        match $command {
            'install' | 'uninstall' => { deploy-profile $profile ($command == install) $apply ('--summary' in $keys) }
            integrate-wsl => {
                if $profile != wsl { invalid 'integrate-wsl requires --profile wsl.' }
                if '--check-host' in $keys and ($keys | length) != 2 { invalid '--check-host cannot be combined with SSH options.' }
                integrate $apply ('--config-only' in $keys) ($flags | get -o -- '--check-host')
            }
            install-flyline => {
                if $profile not-in [linux wsl] { invalid 'install-flyline requires the linux or wsl profile.' }
                install-flyline $apply ($flags | get -o -- '--archive')
            }
        }
    } catch {|err|
        print -e $'dotfiles: ($err.msg)'
        exit 1
    }
}
