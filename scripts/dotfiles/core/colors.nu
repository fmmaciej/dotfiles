# Only validated hex strings enter application-specific syntax.
def palette [dir] {
    let selector = ($dir | path join active)
    let name = (open -r $selector | str replace -r '\r?\n\z' '')
    if $name !~ '^[a-z0-9]+(-[a-z0-9]+)*\z' {
        error make {msg: $'($selector): expected one set name'}
    }
    let file = ($dir | path join $'($name).toml')
    let c = try { open -r $file | from toml } catch { error make {msg: $'($file): invalid TOML or missing color set'} }
    let keys = [background foreground accent dim_foreground border surface hover_surface cursor selection_background selection_foreground]
    for key in ($c | columns) {
        if $key not-in [...$keys ansi brights] { error make {msg: $'($file): unknown color key ($key)'} }
    }
    for key in [...$keys ansi brights] {
        let value = ($c | get -o $key)
        let array = $key in [ansi brights]
        let entries = if $array { $value } else { [$value] }
        if ($entries | describe) !~ '^list<string>' or ($array and ($entries | length) != 8) or ($entries | any {|v| $v !~ '^#[0-9a-fA-F]{6}\z'}) {
            error make {msg: $'($file): invalid ($key); expected #RRGGBB colors'}
        }
    }
    {name: $name, colors: ($c | insert active_foreground $c.brights.7)}
}

def channels [color] {
    $color | str substring 1.. | split chars | chunks 2 | each {|pair| $pair | str join | into int -r 16}
}

def blend [start, end, percent] {
    # Round ties to even, independent of the shell's floating point rounding.
    let hex = (channels $start | zip (channels $end) | each {|pair|
        let value = ($pair.0 * (100 - $percent) + $pair.1 * $percent)
        let n = $value // 100
        let rest = $value mod 100
        let channel = if $rest > 50 or ($rest == 50 and $n mod 2 == 1) { $n + 1 } else { $n }
        $channel | format number | get lowerhex | str substring 2.. | fill -a right -c '0' -w 2
    } | str join)
    '#' + $hex
}

def opencode [c, syntax] {
    let b = $c.brights
    let fg = $c.foreground
    let dim = $c.dim_foreground
    let bg = $c.background
    let sel = $c.selection_background
    let sf = $c.selection_foreground
    let steps = (100..200..900 | each {into string})
    let hues = {red: $b.1, orange: $c.ansi.3, yellow: $b.3, green: $b.2, cyan: $b.6, blue: $b.4, purple: $b.5, accent: $c.accent}
    let shades = ($hues | items {|key,v|
        let light = ([75 50 25] | each {|p| blend $v $b.7 $p})
        let dark = ([0 25 50 70 85 94] | each {|p| blend $v $bg $p})
        [$key ($steps | zip ($light | append $dark) | into record)]
    } | into record)
    let muted = (blend $dim $fg 50)
    let gray = ($steps | zip [$b.7 $fg $muted $dim $b.0 $c.border $c.hover_surface $c.surface $bg] | into record)
    let hue = ($shades | merge {gray: $gray, neutral: '$hue.gray', interactive: '$hue.blue'})
    let feedback = {error: $b.1, warning: $b.3, success: $b.2, info: $b.4}
    let action = {base: transparent, '$hovered': $c.hover_surface, '$focused': $sel, '$selected': $sel, '$pressed': $c.border}
    let base = {
        categorical: [blue purple green orange cyan red]
        text: {
            base: $fg, muted: $muted, faint: $dim, selection: $sf
            action: {
                primary: {base: $fg, '$focused': $sf, '$selected': $sf, '$disabled': $dim}
                secondary: {base: $muted, '$focused': $sf, '$hovered': $fg}
                destructive: {base: $b.1, '$focused': $bg}
            }
            formfield: {base: $fg, '$focused': $b.4, '$disabled': $dim}
            feedback: ($feedback | items {|k,v| [$k {base: $v}]} | into record)
        }
        background: {
            base: $bg, selection: $sel
            raised: {base: $c.surface, high: $c.hover_surface, max: $c.border}
            action: {primary: $action, secondary: $action, destructive: {base: transparent, '$focused': $b.1}}
            formfield: {base: '$background.base'}
            feedback: ($feedback | items {|k,v| [$k {base: '$background.base'}]} | into record)
        }
        border: {base: $c.border}, scrollbar: {base: $dim}
        diff: {
            text: {added: $b.2, removed: '$hue.red.300', context: $fg, hunkHeader: $b.4}
            background: {added: '$hue.green.800', removed: '$hue.red.800', context: $bg}
            highlight: {added: '$hue.green.200', removed: '$hue.red.200'}
            lineNumber: {text: $muted, background: {added: '$hue.green.900', removed: '$hue.red.900'}}
        }
        syntax: ($syntax | insert punctuation $fg)
        markdown: {
            text: $fg, heading: $b.4, link: $b.6, linkText: $b.4, code: $syntax.string
            blockQuote: $muted, emphasis: $b.5, strong: $b.7, horizontalRule: $dim
            listItem: $b.3, listEnumeration: $b.3, image: $b.6, imageText: $b.4, codeBlock: $fg
        }
        '@dialog': {background: {base: '$background.raised.base'}}
    }
    ({base: $base, dark: {hue: $hue}} | to json -i 2) + "\n"
}

# TextMate uses an XML plist. Only dict, array and string nodes are needed.
def plist [value, indent = ''] {
    let kind = ($value | describe)
    let next = $indent + "\t"
    if $kind =~ '^record' {
        let rows = ($value | items {|key,v|
            let label = ({tag: key, content: [$key]} | to xml)
            $next + $label + "\n" + (plist $v $next)
        } | str join "\n")
        $"($indent)<dict>\n($rows)\n($indent)</dict>"
    } else if $kind =~ '^(list|table)' {
        let rows = ($value | each {|v| plist $v $next} | str join "\n")
        $"($indent)<array>\n($rows)\n($indent)</array>"
    } else {
        $indent + ({tag: string, content: [$value]} | to xml)
    }
}

def syntax-colors [c] {
    let b = $c.brights
    let fg = $c.foreground
    let dim = $c.dim_foreground
    let sel = $c.selection_background
    let sf = $c.selection_foreground
    let rules = [
        [comment Comment comment $dim]
        [string 'String Character' string $c.ansi.3]
        [number 'Number Float Boolean Constant' constant $b.2]
        [keyword 'Statement Keyword Conditional Repeat Exception PreProc' 'keyword, storage' $b.5]
        [operator Operator keyword.operator $fg]
        [variable Identifier 'variable, variable.parameter' $b.4]
        [function Function 'entity.name.function, support.function, variable.function' $b.3]
        [type 'Type Structure Typedef' 'entity.name.type, entity.name.class, support.type, support.class' $c.ansi.6]
        [null Special constant.character.escape $b.6]
        [null 'Error ErrorMsg' invalid $b.1]
    ]
    let groups = ($rules | each {|row|
        $row.1 | split row ' ' | each {|g| $'highlight ($g) guifg=($row.3) guibg=NONE'}
    } | flatten)
    let extra = ([
        [Normal $fg NONE] [LineNr $dim NONE] [CursorLineNr $b.3 NONE]
        [Directory $b.4 NONE] [Visual $sf $sel] [Search $c.background $b.3]
        [IncSearch $sf $sel] [ColorColumn NONE $c.surface]
    ] | each {|r| $'highlight ($r.0) gui=NONE guifg=($r.1) guibg=($r.2)'})
    let base = {foreground: $fg, background: $c.background, gutterForeground: $dim, selection: $sel, lineHighlight: $c.surface}
    let scopes = ($rules | each {|r| {scope: $r.2, settings: {foreground: $r.3}}})
    let bat = [
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">'
        '<plist version="1.0">'
        (plist {name: Dotfiles, settings: [{settings: $base} ...$scopes]})
        '</plist>' ''
    ]
    let syntax = ($rules | where {|r| $r.0 != null} | each {|r| [$r.0 $r.3]} | into record)
    {
        vim: (['" Generated by dotfiles; applied after the base colorscheme.' ...$groups ...$extra ''] | str join "\n")
        bat: ($bat | str join "\n")
        opencode: (opencode $c $syntax)
    }
}

def editor-colors [c] {
    let b = $c.brights
    let text = $c.foreground
    let dim = $c.dim_foreground
    let string = $c.ansi.3
    let param = $c.ansi.6
    let fg = $c.selection_foreground
    let bg = $c.selection_background
    let fly = {
        recognised-command: $b.2, unrecognised-command: $b.1, normal-text: $text
        single-quoted-text: $string, double-quoted-text: $string
        env-var: $b.4, unrecognised-env-var: $b.1, bash-reserved: $b.5
        comment: $dim, secondary-text: $dim, inline-suggestion: $dim
        matching-char: $'bold ($b.3)', opening-and-closing-pair: $'bold ($b.3)'
        rainbow-bracket1: $string, rainbow-bracket2: $b.5, rainbow-bracket3: $b.4, rainbow-bracket4: $param
        selected-text: $'($fg) on ($bg)'
    }
    let sg = $"\u{1b}[38;2;(channels $fg | str join ';');48;2;(channels $bg | str join ';')m"
    let ps = {
        Command: $b.2, Error: $b.1, Default: $text, String: $string
        Variable: $b.4, Keyword: $b.5, Parameter: $param, Type: $param, Member: $b.4
        Number: $string, Operator: $text, Comment: $dim, ContinuationPrompt: $dim
        Emphasis: $b.3, InlinePrediction: $dim, ListPrediction: $b.4, ListPredictionTooltip: $dim
        Selection: $sg, ListPredictionSelected: $sg
    }
    {
        flyline: (($fly | items {|k,v| $'($k)=($v)'} | str join "\n") + "\n")
        psreadline: (($ps | to json -i 2) + "\n")
    }
}

def style [fg, bg = '', flags = ''] {
    let pair = if $bg == '' { '' } else { $', bg = "($bg)"' }
    $'{ fg = "($fg)"($pair)($flags) }'
}

def yazi [c] {
    let b = $c.brights
    let dim = $c.dim_foreground
    let bg = $c.background
    let selected = (style $c.selection_foreground $c.selection_background)
    let active = (style $b.7 $c.accent ', bold = true')
    let ui = {
        mgr: {
            cwd: (style $b.4), border_style: (style $dim), find_keyword: (style $b.6 '' ', bold = true, underline = true')
            marker_copied: (style $b.2 $b.2), marker_cut: (style $b.1 $b.1)
            marker_selected: (style $b.3 $b.3), marker_marked: (style $b.6 $b.6)
            count_copied: (style $bg $b.2), count_cut: (style $bg $b.1), count_selected: (style $bg $b.3)
        }
        indicator: {parent: $selected, current: $selected}
        tabs: {active: $active, inactive: (style $c.foreground $c.surface)}
        mode: {
            normal_main: $active, normal_alt: (style $b.4 $c.surface)
            select_main: (style $bg $b.3 ', bold = true'), select_alt: (style $b.3 $c.surface)
            unset_main: (style $bg $b.1 ', bold = true'), unset_alt: (style $b.1 $c.surface)
        }
        status: {
            overall: (style $c.foreground $c.surface), perm_sep: (style $dim), perm_type: (style $b.4)
            perm_read: (style $b.3), perm_write: (style $b.1), perm_exec: (style $b.2)
        }
        notify: {title_info: (style $b.2), title_warn: (style $b.3), title_error: (style $b.1)}
        input: {border: (style $b.4), selected: $selected}
        help: {border: (style $b.4), chord: (style $b.6), hovered: $selected}
    }
    ($ui | items {|k,v|
        let rows = ($v | items {|n,s| $'($n) = ($s)'})
        [$'[($k)]' ...$rows] | str join "\n"
    } | str join "\n\n") + "\n"
}

def eza [c] {
    let b = $c.brights
    let dim = $c.dim_foreground
    let sections = {
        filekinds: {normal: $c.foreground, directory: $b.4, symlink: $c.ansi.6, executable: $b.2, socket: $b.5, pipe: $b.3}
        file_type: {source: $b.3, build: $b.6, compressed: $b.1, document: $b.4, image: $b.5, video: $b.5, music: $b.6, temp: $dim}
        git: {new: $b.2, modified: $b.3, deleted: $b.1, renamed: $b.6, ignored: $dim, conflicted: $b.1}
    }
    let rows = ($sections | items {|k,v|
        let entries = ($v | items {|n,color| $'  ($n): {foreground: "($color)"}'})
        [($k + ':') ...$entries]
    } | flatten)
    let bottom = ({date: $dim, punctuation: $dim, broken_symlink: $b.1, symlink_path: $b.6} | items {|k,v| $'($k): {foreground: "($v)"}'})
    [...$rows ...$bottom ''] | str join "\n"
}

export def render-colors [dir, --all] {
    let set = (palette $dir)
    let c = $set.colors
    let b = $c.brights
    let header = $'Generated by dotfiles from packages/common/.config/dotfiles/colors/($set.name).toml.'
    let mux = {
        bg: $c.background, fg: $c.foreground, accent: $c.accent, dimfg: $c.dim_foreground
        border: $c.border, surface: $c.surface, active_fg: $b.7
    }
    let lua = ($c | items {|k,v|
        let value = if $k in [ansi brights] { '{ ' + ($v | each {to json -r} | str join ', ') + ' }' } else { $v | to json -r }
        $'  ($k) = ($value),'
    } | sort | str join "\n")
    let tmux = ($mux | items {|k,v| $'set -g @($k) "($v)"'} | str join "\n")
    let meanings = {
        Base: $c.foreground, Muted: $c.dim_foreground, Title: $b.4, Guidance: $b.6, Important: $b.3
        Annotation: $c.ansi.6, AlertInfo: $b.2, AlertWarn: $b.3, AlertError: $b.1
    }
    let local = {
        lua: ([('-- ' + $header) 'return {' $lua '}' ''] | str join "\n")
        tmux: $"# ($header)\n($tmux)\n"
        json: (($mux | to json -i 2) + "\n")
        atuin: ($"# ($header)\n" + ({theme: {name: dotfiles}, colors: $meanings} | to toml))
        yazi: $"# ($header)\n(yazi $c)"
    }
    if not $all { return $local }
    let star = {blue: $b.4, yellow: $b.3, red: $b.1, green: $b.2, white: $c.foreground, magenta: $b.5}
    let picker = {
        fg: $c.foreground, 'fg+': $c.selection_foreground, 'bg+': $c.selection_background
        hl: $c.ansi.6, 'hl+': $b.6, prompt: $b.4, pointer: $b.4, marker: $b.2
        header: $b.3, info: $c.dim_foreground, border: $c.dim_foreground
    }
    let skim = ($picker | items {|k,v| $'($k):#($v)'} | str join ',')
    $local | merge (editor-colors $c) | merge (syntax-colors $c) | merge {
        starship: ("[palettes.dotfiles]\n" + ($star | to toml))
        skim: $"# ($header)\n--color=($skim)\n"
        eza: $"# ($header)\n(eza $c)"
    }
}
