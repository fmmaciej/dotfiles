use paths.nu *

# All Stow invocations use a private cwd and HOME: a user's .stowrc may
# otherwise enable --adopt, even with an explicit target and package.
export def run-stow [group, scratch, install, --apply] {
    let g = $group
    cd $scratch
    hide-env -i PERL5LIB PERL5OPT STOW_DIR STOW_TARGET
    $env.HOME = $scratch
    let action = if $install { '--stow' } else { '--delete' }
    let mode = if $apply { [] } else { ['--simulate' '--verbose=1'] }
    let ignore = if $g.ignore == '' { [] } else { [$'--ignore=($g.ignore)'] }
    let result = if $nu.os-info.name == windows {
        # Native Nu drives MSYS2 Perl; only the arguments to Stow are POSIX.
        let dir = (^cygpath -u $g.dir | str trim -r)
        let dest = (^cygpath -u $g.target | str trim -r)
        $env.HOME = (^cygpath -u $scratch | str trim -r)
        ^perl /usr/bin/stow --no-folding $'--dir=($dir)' $'--target=($dest)' ...$ignore $action ...$mode $g.name | complete
    } else {
        ^stow --no-folding $'--dir=($g.dir)' $'--target=($g.target)' ...$ignore $action ...$mode $g.name | complete
    }
    if $result.exit_code != 0 { fail $'Stow failed for ($g.name): ($result.stderr)' }
    if not $apply { return $result }
}

def relative [text] {
    if $text =~ '(^/|//|/$|(^|/)\.+(/|$)|\\|[\r\n])' or $text == '' {
        fail $'Ambiguous Stow path: ($text)'
    }
    $text
}

export def parse-plan [result, target, context] {
    let lines = ($result.stderr | str replace -r '\n\z' '' | split row "\n")
    if $result.stdout != '' or ($lines | last) != 'WARNING: in simulation mode so not modifying filesystem.' {
        fail $'Unrecognized Stow simulation output for ($context)'
    }
    mut plan = {LINK: [], sources: [], UNLINK: [], MKDIR: [], blocked: []}
    for line in ($lines | drop 1) {
        if $line =~ '\r| \((duplicates|reverts) previous action\)$' { fail $'Ambiguous Stow operation: ($line)' }
        if $line =~ '^WARNING: skipping (protected|marked Stow) directory ' {
            let marker = if ($line | str contains 'protected') { '.nonstow' } else { '.stow' }
            let text = ($line | str replace -r '^WARNING: skipping (protected|marked Stow) directory ' '')
            let dir = if $text == '.' { '' } else { relative $text }
            if not ($target | path join $dir $marker | path exists) { fail $'Unverified Stow marker: ($line)' }
            $plan.blocked = ($plan.blocked | append {dir: $dir, marker: $marker})
            continue
        }
        let parts = ($line | split row -n 2 ': ')
        if ($parts | length) != 2 or $parts.0 not-in [LINK UNLINK MKDIR 'Ignoring an absolute symlink'] {
            fail $'Unrecognized Stow diagnostic under ($context): ($line)'
        }
        let op = $parts.0
        let fields = ($parts.1 | split row ' => ')
        let pair = $op in [LINK 'Ignoring an absolute symlink']
        if ($fields | length) != (if $pair { 2 } else { 1 }) {
            fail $'Ambiguous Stow operation at ($context | path join $parts.1)'
        }
        let path = (relative $fields.0)
        let dest = (under $target $path)
        if $op == 'Ignoring an absolute symlink' {
            if $fields.1 !~ '^/' or (kind $dest) != symlink or (read-link $dest) != $fields.1 {
                fail $'Unverified absolute symlink: ($dest)'
            }
            continue
        }
        let prior = ($plan | get $op)
        if $path in $prior { fail $'Duplicate Stow ($op): ($context | path join $path)' }
        if $op == 'LINK' {
            let raw = $fields.1
            let source = (link-source $dest $raw)
            if $raw =~ '//|/$|(^|/)\.(/|$)' or $source == null {
                fail $'Invalid Stow LINK source at ($dest): ($raw)'
            }
            $plan.LINK = ($prior | append $path)
            $plan.sources = ($plan.sources | append $source)
        } else {
            $plan = ($plan | update $op ($prior | append $path))
        }
    }
    $plan
}

export def verify-sources [plan, group, context] {
    for pair in ($plan.LINK | zip $plan.sources) {
        let source = (under ($group.dir | path join $group.name) $pair.0)
        if $pair.1 != $source or (kind $source) != file {
            fail $'Wrong Stow LINK source at ($context | path join $pair.0): ($pair.1); expected ($source)'
        }
    }
}

# Discover package membership using GNU Stow itself, including native ignores.
export def manifest [group, scratch] {
    let empty = ($scratch | path join empty)
    let test = ($group | update target $empty)
    let plan = (parse-plan (run-stow $test $scratch true) $empty $group.target)
    if ($plan.UNLINK | is-not-empty) or ($plan.blocked | is-not-empty) { fail 'Unexpected operation in empty Stow target' }
    verify-sources $plan $test $group.target
    for path in ($plan.LINK | append $plan.MKDIR) {
        portable $path
        let parent = ($path | split row '/' | drop 1 | str join '/')
        if $parent != '' and $parent not-in $plan.MKDIR { fail $'Missing Stow MKDIR: ($parent)' }
        if ($path | path basename | str lowercase) in [.stow .nonstow] { fail $'Unexpected Stow marker: ($path)' }
    }
    $group | merge {files: $plan.LINK, dirs: $plan.MKDIR}
}

export def compare-plan [group, plan, wanted, dirs, install] {
    let expected = if $install { {LINK: $wanted, UNLINK: [], MKDIR: $dirs} } else { {LINK: [], UNLINK: $wanted, MKDIR: []} }
    for op in [LINK UNLINK MKDIR] {
        let actual = ($plan | get $op)
        let required = ($expected | get $op)
        for path in $actual {
            if $path not-in $required { fail $'Unexpected Stow ($op): ($group.target | path join $path)' }
        }
        for path in $required {
            if $path in $actual { continue }
            for block in $plan.blocked {
                if $block.dir == '' or $path == $block.dir or ($path | str starts-with ($block.dir + '/')) {
                    fail $'Stow marker ($group.target | path join $block.dir $block.marker) blocks ($op) at ($path)'
                }
            }
            fail $'Missing Stow ($op): ($group.target | path join $path)'
        }
    }
}

export def preflight [group, scratch, install] {
    let g = $group
    mut check = $g
    if $g.generated {
        let missing = ($g.links | where {|link| (kind $link.source) != file})
        if ($missing | is-not-empty) {
            if 'owned' in $g.links.state { fail $'Missing generated source: ($missing.0.source)' }
            if not $install { return false }
            $check.dir = ($scratch | path join generated)
        }
    }
    if (obstruction $g.target) != null or (kind $g.target) != dir {
        if not $install { return false }
        $check.target = ($scratch | path join empty)
    }
    for rel in ([''] | append $g.dirs) {
        let dir = (under $check.target $rel)
        if (obstruction $dir) != null or (kind $dir) != dir { continue }
        for name in [.stow .nonstow] {
            let marker = ($dir | path join $name)
            if (kind $marker) == symlink { fail $'Stow marker ($marker) is a symlink' }
        }
        # Stow also checks unrelated dangling links on delete. Its task
        # stream has no escaping for embedded line breaks.
        if not $install {
            for entry in (children $dir) {
                if (kind $entry) == symlink { read-link $entry | ignore }
            }
        }
    }
    let state = if $install { 'absent' } else { 'owned' }
    let wanted = ($g.links | where state == $state | get relative)
    let dirs = if $install { $g.dirs | where {|p| (kind ($check.target | path join $p)) == absent} } else { [] }
    let plan = (parse-plan (run-stow $check $scratch $install) $check.target $g.target)
    verify-sources $plan $check $g.target
    compare-plan $g $plan $wanted $dirs $install
    ($wanted | is-not-empty) or ($dirs | is-not-empty)
}
