use paths.nu *
use render.nu render-toml
use colors.nu render-colors
use stow-plan.nu manifest

const root = (path self ../../..)
const packages = ($root | path join packages)

# Never recurse through directory links. Include hidden and ignored inputs
# in these checks; Stow remains responsible for selecting the deployed files.
def check-tree [dir, allowed = null] {
    for path in (children $dir) {
        if $allowed != null and $path not-in $allowed {
            fail $'Unexpected generated member: ($path)'
        }
        let type = (kind $path)
        if $type not-in [file dir] { fail $'Unexpected link or special file: ($path)' }
        portable ($path | path basename)
        if $type == dir { check-tree $path $allowed }
    }
}

export def profile-packages [profile] {
    let names = (open -r ($root | path join profiles $profile) | lines
        | each {str replace -r '#.*$' '' | str trim} | where {|name| $name != ''})
    if ($names | is-empty) or ($names | uniq | length) != ($names | length) { fail 'Empty profile or duplicate package' }
    if 'tmux' in $names and 'psmux' in $names { fail 'GNU tmux and psmux cannot share one HOME.' }
    for name in $names {
        if $name !~ '^[a-z0-9]+(-[a-z0-9]+)*$' { fail $'Invalid package name: ($name)' }
        let dir = ($packages | path join $name)
        if (obstruction $dir) != null or (kind $dir) != dir { fail $'Missing or redirected package: ($dir)' }
        let base = ($name | str replace -r '-(linux-remote|linux|wsl|windows|mac)$' '')
        if $base != $name and ($base not-in $names or $name != $'($base)-($profile)') {
            fail $'Invalid platform overlay: ($name)'
        }
        check-tree $dir
    }
    $names
}

def package [scratch, name, target, ignore = '', dir = $packages] {
    manifest {dir: $dir, name: $name, target: $target, ignore: $ignore, generated: false} $scratch
}

def generated [profile, name, target, entries] {
    let dir = ($root | path join .generated $profile)
    let base = ($dir | path join $name)
    let files = $entries.relative
    let dirs = ($files | each {|file|
        let parts = ($file | split row '/' | drop 1)
        $parts | enumerate | each {|item| $parts | first ($item.index + 1) | str join '/'}
    } | flatten | uniq)
    let allowed = ($files | append $dirs | each {|item| under $base $item})
    for file in $files { safe-output (under $base $file) }
    if (kind $base) == dir { check-tree $base $allowed }
    {
        dir: $dir, name: $name, target: $target, generated: true, ignore: ''
        files: $files, dirs: $dirs, outputs: $entries
    }
}

def color-groups [names, profile, home, install] {
    let catalog = [
        [app fmt relative];
        [wezterm lua .config/dotfiles/colors.lua]
        [tmux tmux .config/dotfiles/colors.tmux]
        [psmux json .config/dotfiles/colors.json]
        [atuin atuin .config/atuin/themes/dotfiles.toml]
        [yazi yazi .config/yazi/theme.toml]
    ]
    let selected = ($catalog | where app in $names)
    if ($selected | is-empty) { return [] }
    if 'common' not-in $names { fail 'Shared palettes require the common package.' }
    let colors = if $install { render-colors ($packages | path join common .config dotfiles colors) } else { {} }
    # Keep the original Stow roots for already deployed generated links.
    $selected | group-by {|row|
        if $row.app in [atuin yazi] or ($row.app == wezterm and $profile == linux) {
            $'colors-($row.app)'
        } else { 'colors' }
    } | items {|name,rows|
        let entries = ($rows | each {|row| {relative: $row.relative, content: ($colors | get -o $row.fmt)}})
        generated $profile $name $home $entries
    }
}

export def groups [profile, home, install, scratch] {
    let names = (profile-packages $profile)
    let windows = $profile == windows
    mut result = []
    for name in $names {
        let group = match $name {
            'atuin' | 'yazi' => {
                let rel = if $name == atuin { '.config/atuin/config.toml' } else { '.config/yazi/yazi.toml' }
                let variant = $'($name)-($profile)'
                let overlay = ($packages | path join $variant $rel)
                let base = ($packages | path join $name $rel)
                let sources = if $variant in $names and (kind $overlay) == file { [$base $overlay] } else { [$base] }
                let content = if $install { render-toml $sources }
                generated $profile $name $home [{relative: $rel, content: $content}]
            }
            'nushell' => {
                if $windows and $env.DOTFILES_SKIP_NU? == '1' { continue }
                let target = (absolute $env.DOTFILES_NU_AUTOLOAD)
                let content = if $install { open -r (absolute $env.DOTFILES_NU_INIT_FILE) }
                generated $profile $name $target [{relative: dotfiles-atuin.nu, content: $content}]
            }
            'powershell' if $windows => {
                let docs = ($packages | path join powershell Documents)
                $result = ($result | append (package $scratch PowerShell (absolute $env.DOTFILES_PWSH_TARGET) '' $docs))
                $result = ($result | append (package $scratch WindowsPowerShell (absolute $env.DOTFILES_WINPS_TARGET) '' $docs))
                package $scratch $name $home '^Documents$'
            }
            'vim' if $windows => {
                $result = ($result | append (package $scratch .vim ($home | path join vimfiles) '' ($packages | path join vim)))
                package $scratch $name $home '^\.vim$'
            }
            'navi' if $windows => { package $scratch $name $home '^\.config/navi/(bin|init\.bash)$' }
            'tmux' => { package $scratch $name $home '^\.tmux/remote-colors\.tmux$' }
            'bash' if $profile == linux => { package $scratch $name $home '^\.local/bin/wsl-open$' }
            _ => {
                if $name =~ '^(atuin|yazi)-' { continue }
                package $scratch $name $home
            }
        }
        if ($group.files | is-not-empty) { $result = ($result | append $group) }
    }
    let colors = (color-groups $names $profile $home $install)
    {names: $names, groups: ($result | append $colors)}
}
