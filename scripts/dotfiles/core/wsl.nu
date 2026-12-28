use paths.nu *

def windows [command] {
    let response = (^powershell.exe -NoLogo -NoProfile -NonInteractive -Command $command | complete)
    if $response.exit_code != 0 { fail 'Windows interop failed. Check powershell.exe.' }
    $response.stdout | str replace -r '\r?\n\z' ''
}

def check-host [name] {
    let labels = ($name | str replace -r '\.\z' '' | split row '.')
    if ($name | str length) > 254 or ($labels | any {|s| $s !~ '^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\z'}) {
        fail 'Expected a DNS host name.'
    }
    let query = "$ErrorActionPreference='Stop'; [Net.Dns]::GetHostAddresses('" + $name + "') | ForEach-Object { $_.IPAddressToString }"
    let win = (windows $query | lines | each {str trim | str lowercase} | uniq | sort)
    # -A disables AI_ADDRCONFIG so loopback-only IPv6 is still visible.
    let answer = (^getent -A ahosts $name | complete)
    let result = if $answer.exit_code == 3 or $answer.stderr =~ 'invalid option|unrecognized option' {
        ^getent ahosts $name | complete
    } else { $answer }
    let local = ($result.stdout | lines | each {split row -r '\s+' | first | str lowercase} | uniq | sort)
    print $'Windows: ($win | str join ", ")'
    print $'WSL: ($local | str join ", ")'
    if $result.exit_code != 0 or ($local | is-empty) or ($win | is-empty) or ($win | append $local | any {|addr| $addr !~ '^[0-9a-f:.]+(%[0-9]+)?$'}) {
        fail 'Lookup failed. Check Windows interop and WSL 2 DNS tunneling (docs/wsl.md).'
    }
    if $win != $local { fail 'Address sets differ. Review local hosts and DNS settings (docs/wsl.md).' }
    print '[OK] Address sets match.'
}

# Inspect metadata only. Unrecognized files may be private keys.
def check-path [path, type, uid, --private] {
    if (kind $path) != $type { fail $'Expected a real ($type): ($path)' }
    let info = if $nu.os-info.name == macos { ^stat -f '%u %Lp' $path } else { ^stat -c '%u %a' -- $path }
    let fields = ($info | str trim | split row ' ')
    let mode = $fields.1
    let mask = if $private { '^[0-7]00$' } else { '^[0-7][0145][0145]$' }
    if $fields.0 != $uid or $mode !~ $mask or ($private and $type == file and $mode not-in ['400' '600']) {
        fail $'Unsafe ownership or permissions: ($path). Check DrvFs metadata and modes.'
    }
    ^test -r $path
    if $type == dir { ^test -x $path }
    $mode
}

def check-tree [dir, uid] {
    check-path $dir dir $uid | ignore
    for path in (children $dir) {
        if (kind $path) == dir { check-tree $path $uid } else { check-path $path file $uid | ignore }
    }
}

def shareable [source, uid] {
    for path in (children $source) {
        let name = ($path | path basename)
        if $name in [config config.d known_hosts] { continue }
        if ($name | str lowercase) in [authorized_keys authorized_keys2 rc environment] { return false }
        let safe = try {
            check-path $path file $uid --private=(not ($name | str ends-with '.pub')) | ignore
            true
        } catch { false }
        if not $safe { return false }
    }
    true
}

def matches [link, source] {
    (kind $link) == symlink and ($link | path exists) and ($link | path expand -s) == $source
}

def share [home, source, config_only, apply] {
    let uid = (^id -u | str trim)
    check-path $home dir $uid | ignore
    let mode = (check-path $source dir $uid)
    let target = ($home | path join .ssh)
    let type = (kind $target)
    if $type == symlink and ($config_only or not (matches $target $source)) {
        fail $'Conflicting SSH link: ($target)'
    }
    if $type not-in [absent symlink] { check-path $target dir $uid --private | ignore }
    mut links = []
    for name in [config config.d known_hosts] {
        let path = ($source | path join $name)
        if (kind $path) == absent { continue }
        if $name == 'config.d' { check-tree $path $uid } else { check-path $path file $uid | ignore }
        $links = ($links | append {link: ($target | path join $name), path: $path})
    }
    let whole = not $config_only and $type != dir and ($mode | str ends-with '00') and (shareable $source $uid)
    if $whole {
        $links = [{link: $target, path: $source}]
    } else {
        if $type == symlink { fail 'Existing .ssh link is no longer safe to share.' }
        if ($links | is-empty) { fail 'No Windows SSH configuration to share.' }
        print 'Configuration only: use a WSL-accessible SSH agent or local keys.'
    }
    mut pending = []
    for pair in $links {
        let label = $'($pair.link) -> ($pair.path)'
        if (matches $pair.link $pair.path) {
            print $'  [OK]      ($label)'
        } else if (kind $pair.link) != absent {
            fail $'Conflict: ($pair.link) already exists. Review it before sharing SSH settings.'
        } else {
            $pending = ($pending | append $pair)
            print $'  [LINK]    ($label)'
        }
    }
    if not $apply { print 'Preview only. Use --apply to create missing links.'; return }
    if ($pending | is-empty) { return }
    if not $whole and $type == absent { ^mkdir -m 700 $target }
    # Pin the physical working directory in the same process that calls ln.
    # Never follow a newly substituted directory or overwrite a destination.
    let flag = if $nu.os-info.name == macos { '-sh' } else { '-sT' }
    for pair in $pending {
        let parent = ($pair.link | path dirname)
        ^bash --noprofile --norc -c 'cd -P -- "$1" && [[ $PWD == "$1" && ! -L "$1" ]] && exec ln "$2" "$3" "$4"' dotfiles $parent $flag $pair.path ($pair.link | path basename)
    }
}

export def integrate [apply, config_only, host] {
    let kernel = ($nu.os-info.kernel_version | str lowercase)
    if ($env.WSL_DISTRO_NAME? | is-empty) and ($env.WSL_INTEROP? | is-empty) and $kernel !~ 'microsoft' {
        fail 'Run integrate-wsl inside WSL with Windows interop enabled.'
    }
    if $host != null { check-host $host; return }
    print 'Windows integration:'
    if $kernel =~ 'wsl2' { print '  [OK]      WSL 2' }
    for tool in [powershell.exe wslpath explorer.exe clip.exe git-credential-manager.exe] {
        let tag = if (which $tool | is-empty) { '[MISSING]' } else { '[OK]     ' }
        print $'  ($tag) ($tool)'
    }
    print '  [INFO]    DNS not tested. Use dot wsl --check-host NAME.'
    let profile = (windows '[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); [Console]::WriteLine($env:USERPROFILE)')
    one-line $profile
    if $profile !~ '^[a-zA-Z]:[\\/]' { fail 'Cannot determine Windows USERPROFILE.' }
    let mount = (^wslpath -u $profile | str replace -r '\r?\n\z' '')
    let win = (absolute $mount | path expand -s)
    let home = (absolute $env.HOME | path expand -s)
    if (($home + '/') | str starts-with ($win + '/')) or (($win + '/') | str starts-with ($home + '/.ssh/')) {
        fail 'Use a separate Linux HOME inside WSL.'
    }
    print "  [OK]      Windows interop\n\nSSH:"
    share $home ($win | path join .ssh) $config_only $apply
}
