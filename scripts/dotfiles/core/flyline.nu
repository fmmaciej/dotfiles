use paths.nu *

const tag = 'remote-ssh-v1.10.0-pr974.aae68bb4.r5-linux.1'
const asset = 'flyline-1.10.0-pr974.aae68bb4.r5-x86_64-unknown-linux-gnu.tar.gz'
const digest = '4c671e22ed701893163f9cbd3a7d2f54d7e3584f23b8d83825e06d7750be131e'
const source = 'd037c075ed30a61080873985ea2621d743ddfc64'
const members = [LICENSE-GPLv3 LICENSE-MIT libflyline.so provenance.json]

def stage [archive, work, release, current] {
    let file = ($work | path join archive.tar.gz)
    if $archive == null {
        let url = $'https://github.com/fmmaciej/flyline/releases/download/($tag)/($asset)'
        try {
            ^curl --fail --location --proto '=https' --proto-redir '=https' --tlsv1.2 --connect-timeout 15 --max-time 180 --retry 2 --output $file $url
        } catch { fail $'Could not download ($url). The release must be published first.' }
    } else {
        cp $archive $file
    }
    if (open -r $file | hash sha256) != $digest { fail 'SHA-256 mismatch; nothing installed.' }
    if (^tar -tzf $file | lines | sort) != $members { fail 'Unexpected archive contents.' }
    let payload = ($work | path join payload)
    mkdir $payload
    # Never extract paths, links or modes from the archive.
    for name in $members {
        let out = ($payload | path join $name)
        ^tar -xOzf $file $name | save -r $out
        ^chmod (if $name == 'libflyline.so' { '755' } else { '644' }) $out
    }
    let proof = (open ($payload | path join provenance.json))
    if $proof.source_commit != $source { fail 'Unexpected source commit.' }
    if $proof.target != 'x86_64-unknown-linux-gnu' { fail 'Unexpected library target.' }
    let header = (open -r ($payload | path join libflyline.so) | bytes at 0..19 | encode hex | str lowercase)
    if $header !~ '^7f454c460201.{20}03003e00$' { fail 'Expected an x86_64 ELF shared library.' }
    if (kind $release) != absent {
        if (kind $release) != dir { fail 'Refusing a conflicting release path.' }
        for name in $members {
            let existing = ($release | path join $name)
            if (kind $existing) != file or (open -r $existing | hash sha256) != (open -r ($payload | path join $name) | hash sha256) {
                fail 'Existing release differs; refusing to overwrite it.'
            }
        }
    } else {
        ^mv -T -- $payload $release
    }
    let next = ($work | path join current)
    ^ln -s -- $release $next
    ^mv -Tf -- $next $current
}

export def install-flyline [apply, archive] {
    if not $apply {
        print 'Would install the checksum-pinned Flyline release. Preview only; no download. Use --apply.'
        return
    }
    if (^uname -s | str trim) != Linux or (^uname -m | str trim) != 'x86_64' { fail 'Requires x86_64 Linux.' }
    let libc = (^getconf GNU_LIBC_VERSION | parse -r '^glibc (?<major>\d+)\.(?<minor>\d+)')
    if ($libc | is-empty) or ($libc.0.major | into int) < 2 or ($libc.0.major == '2' and ($libc.0.minor | into int) < 39) {
        fail 'Requires glibc 2.39+.'
    }
    if (^bash --noprofile --norc -c 'printf "%s.%s" "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"') != '5.3' {
        fail 'Requires Bash 5.3.'
    }
    let data = ($env.XDG_DATA_HOME? | default -e ($env.HOME | path join .local share))
    let prefix = (absolute $data | path join dotfiles flyline)
    let release = ($prefix | path join $digest)
    let current = ($prefix | path join current)
    if (kind $current) == symlink {
        let raw = (read-link $current)
        if ($raw | path dirname) != $prefix or ($raw | path basename) !~ '^[0-9a-f]{64}$' {
            fail 'Refusing to replace an unmanaged current symlink.'
        }
    } else if (kind $current) != absent { fail 'Refusing to replace a non-symlink current path.' }
    mkdir $prefix
    let work = (mktemp -d -p $prefix '.install-XXXXXXXX')
    try { stage $archive $work $release $current } catch {|err|
        rm -rpf $work
        fail $err.msg
    }
    rm -rpf $work
    print $'Installed ($release)/libflyline.so'
    print 'Flyline loads automatically in new interactive Bash sessions using the dotfiles configuration.'
}
