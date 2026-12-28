export def fail [message: string] { error make {msg: $message} }

export def one-line [text: string] {
    if $text =~ '[\r\n]' {
        let label = ($text | str replace -a "\n" '\n' | str replace -a "\r" '\r')
        fail $"Ambiguous Stow path \(line break\): '($label)'"
    }
}

# Nushell interprets components like "..." as multiple parent steps, even
# with path expand --no-symlink. Reject them before any filesystem lookup.
export def absolute [path: string] {
    one-line $path
    let prefix = if $nu.os-info.name == windows { '^[A-Za-z]:[\\/]' } else { '^/' }
    if $path !~ $prefix or ($path | path split | any {|p| $p =~ '^\.{2,}$'}) {
        fail $'Expected an unambiguous absolute path: ($path)'
    }
    $path | path split | path join
}

export def portable [relative: string] {
    if $relative !~ '^[\x20-\x7e]+\z' or ($relative | split row '/' | any {|p| $p =~ '^\.*$|[\\:]|[. ]$'}) {
        fail $'Expected a portable ASCII package path: ($relative)'
    }
}

# GNU Stow reports POSIX names even when Nu is a native Windows process.
export def under [root, relative] {
    $root | path join ...($relative | split row '/')
}

export def kind [path] {
    if ($path | path exists -n) { $path | path type } else { 'absent' }
}

# ls formats control characters for display; glob returns the real names.
# Use a fixed pattern so brackets and spaces in HOME are always literal.
export def children [dir] {
    cd $dir
    let paths = (glob '*')
    if ($paths | length) != (ls -a | length) { fail $'Cannot enumerate ($dir) reliably' }
    for path in $paths {
        one-line $path
        if ($path | path basename) =~ '^\.{3,}$' { fail $'Expected a portable ASCII package path: ($path)' }
    }
    $paths
}

# Return the first non-directory ancestor without following it.
export def obstruction [dir] {
    mut p = $dir
    mut parents = []
    loop {
        $parents = ($parents | prepend $p)
        let parent = ($p | path dirname)
        if $parent == $p { break }
        $p = $parent
    }
    for path in $parents {
        let type = (kind $path)
        if $type == 'absent' { break }
        if $type != 'dir' { return $path }
    }
    null
}

export def safe-output [path] {
    let bad = (obstruction ($path | path dirname))
    if $bad != null or (kind $path) not-in [absent file] {
        fail $'Generated path is not a regular path: ($bad | default $path)'
    }
}

export def publish [path, content] {
    safe-output $path
    let dir = ($path | path dirname)
    mkdir $dir
    let tmp = (mktemp -p $dir '.dotfiles-XXXXXXXX')
    try {
        $content | save -rf $tmp
        if $nu.os-info.name != windows { ^chmod 644 $tmp }
        mv -f $tmp $path
    } catch {|err|
        rm -f $tmp
        fail $err.msg
    }
}

export def read-link [path] {
    let result = (^readlink $path | complete)
    if $result.exit_code != 0 { fail $'Cannot read symlink: ($path)' }
    let link = ($result.stdout | str replace -r '\n\z' '')
    one-line $link
    $link
}

# Do not normalize away a symlink/.. traversal. Only initial ".." are safe.
export def link-source [destination, raw] {
    if $raw =~ '^(/|[A-Za-z]:)|\\' { return null }
    let parts = ($raw | split row '/' | where {|x| $x not-in ['' '.']})
    let tail = ($parts | skip while {|x| $x == '..'})
    if ($tail | is-empty) or ($tail | any {|x| $x =~ '^\.{2,}$'}) { return null }
    let levels = 1 + ($parts | length) - ($tail | length)
    $destination | path dirname -n $levels | path join ...$tail
}
