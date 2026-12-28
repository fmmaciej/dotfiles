use paths.nu *
use profiles.nu groups
use stow-plan.nu [preflight run-stow]

# Check destinations across packages, including redirected Windows roots.
# Case-only differences are always rejected, regardless of filesystem policy.
export def collisions [groups] {
    let rows = ($groups | each {|g|
        let files = ($g.files | each {|path| {path: (under $g.target $path), file: true}})
        let dirs = ($g.dirs | each {|path| {path: (under $g.target $path), file: false}})
        mut parent = $g.target
        mut roots = []
        loop {
            $roots = ($roots | append {path: $parent, file: false})
            let next = ($parent | path dirname)
            if $next == $parent { break }
            $parent = $next
        }
        [...$roots ...$files ...$dirs]
    } | flatten)
    let by_name = ($rows | group-by {|row| $row.path | str uppercase | str lowercase})
    let repeated = ($by_name | values | where {|rows| ($rows | length) > 1})
    let duplicates = ($repeated | where {|rows| ($rows | where file | length) > 1} | flatten | get -o path | default [])
    if ($duplicates | is-not-empty) { fail $'Packages collide at ($duplicates | str join ", ")' }
    for matches in $repeated {
        let files = ($matches | where file)
        if ($files | is-not-empty) {
            let dir = ($matches | where file == false | first)
            let prefix = $dir.path + (char path_sep)
            let child = ($rows | where {|r| $r.file and ($r.path | str starts-with $prefix)} | get path | get -o 0 | default $dir.path)
            fail $'Package file/directory collision at ($files.0.path): ($child) needs ($dir.path) as a directory'
        }
        if ($matches.path | uniq | length) > 1 { fail $'Package directories collide: ($matches.path | uniq | str join ", ")' }
    }
}

def inspect [g, relative] {
    let dest = (under $g.target $relative)
    let source = (under ($g.dir | path join $g.name) $relative)
    let link = {dest: $dest, source: $source, relative: $relative}
    let bad = (obstruction ($dest | path dirname))
    if $bad != null {
        return ($link | merge {state: foreign, conflict: $bad, reason: 'not a real directory'})
    }
    let type = (kind $dest)
    if $type == absent { return ($link | insert state absent) }
    let reason = if $type == symlink {
        let raw = (read-link $dest)
        if (link-source $dest $raw) == $source { return ($link | insert state owned) }
        if $raw =~ '^(/|[A-Za-z]:)' { 'absolute symlink' } else { 'foreign symlink' }
    } else { $type }
    $link | merge {state: foreign, conflict: $dest, reason: $reason}
}

def conflicts [profile, home, layout, install, summary] {
    let links = ($layout.groups | each {|g| $g.links} | flatten)
    mut conflicts = []
    if $install {
        if $profile == windows {
            for name in [.psmux.conf .psmuxrc] {
                let path = ($home | path join $name)
                if (kind $path) != absent { fail $'($path) takes precedence over .tmux.conf. Review it manually.' }
            }
        }
        for app in [[vim .config/vim/platform.vim] [wezterm .config/wezterm/platform.lua] [tmux .tmux/platform.conf]] {
            let path = (under $home $app.1)
            if $app.0 in $layout.names and $path not-in $links.dest and (obstruction ($path | path dirname)) == null and (kind $path) != absent {
                if not $summary { fail $'Conflict: ($path) is not selected by profile ($profile).' }
                $conflicts = ($conflicts | append $path)
            }
        }
    }
    for link in ($links | where state == foreign) {
        let message = $'($link.conflict): ($link.reason); expected symlink -> ($link.source)'
        if not $install {
            print -e $'KEEP ($message)'
        } else if not $summary {
            fail $'Conflict: ($message). Resolve manually and rerun.'
        } else {
            $conflicts = ($conflicts | append $link.conflict)
        }
    }
    if ($conflicts | is-not-empty) {
        print -e "\nConflicts:"
        for path in ($conflicts | uniq | sort) {
            let display = ($path | str replace ($home + (char path_sep)) '~/')
            print -e $'  [CONFLICT] ($display)'
        }
        fail 'Review existing files and retry. No configuration overwritten.'
    }
    $links
}

def execute [profile, home, install, apply, summary, scratch] {
    let layout = (groups $profile $home $install $scratch)
    collisions $layout.groups
    let checked = ($layout | update groups ($layout.groups | each {|g|
        $g | insert links ($g.files | each {|rel| inspect $g $rel})
    }))
    let links = (conflicts $profile $home $checked $install $summary)
    mut changed = []
    if $install {
        for g in ($checked.groups | where generated) {
            for item in $g.outputs {
                let path = (under ($g.dir | path join $g.name) $item.relative)
                let stage = (under ($scratch | path join generated $g.name) $item.relative)
                mkdir ($stage | path dirname)
                $item.content | save -r $stage
                if (kind $path) == absent or (open -r $path) != $item.content {
                    $changed = ($changed | append {path: $path, content: $item.content})
                }
            }
        }
    }
    # Materialize the complete preflight before writing anything outside scratch.
    let active = ($checked.groups | where {|g| preflight $g $scratch $install} | collect)
    let new = ($links | where state == absent | length)
    if not $summary {
        for link in $links {
            if $install and $link.state == absent { print $'LINK ($link.dest) -> ($link.source)' }
            if not $install and $link.state == owned { print $'UNLINK ($link.dest) -> ($link.source)' }
        }
        for item in $changed { print $'RENDER ($item.path)' }
    }
    if not $apply {
        if $summary { print $'  Would render: ($changed | length), new links: ($new)' }
        print 'Preview only. Use --apply to make changes.'
        return
    }
    for item in $changed { publish $item.path $item.content }
    for group in $active {
        mkdir $group.target
        run-stow $group $scratch $install --apply
    }
    if $summary {
        let suffix = if ($changed | is-empty) and ($active | is-empty) { ' already up to date' } else { '' }
        print $'  [OK]      Configuration($suffix)'
        print $'  [OK]      New Stow links: ($new)'
    }
}

export def deploy-profile [profile, install, apply, summary] {
    let home = (absolute $env.HOME)
    let work = (mktemp -d -t dotfiles-XXXXXXXX | path expand -s)
    try {
        mkdir ($work | path join empty)
        execute $profile $home $install $apply $summary $work
    } catch {|err|
        rm -rpf $work
        fail $err.msg
    }
    rm -rpf $work
}
