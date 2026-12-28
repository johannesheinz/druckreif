#let theme = (
  width: $theme.page.width$, height: $theme.page.height$,
  two-sided: $if(theme.page.twoSided)$true$else$false$endif$,
  top: $theme.page.margins.top$, bottom: $theme.page.margins.bottom$,
  inside: $theme.page.margins.inside$ + $theme.page.bindingOffset$, outside: $theme.page.margins.outside$,
  body-font: "$theme.fonts.body$", heading-font: "$theme.fonts.heading$", code-font: "$theme.fonts.code$",
  size: $theme.text.sizePt$pt, line-height: $theme.text.lineHeight$,
  justify: "$theme.text.align$" == "justify", indent: "$theme.text.paragraphStyle$" == "indent",
  scale: $theme.headings.scale$,
  numbered: $if(theme.headings.numbered)$true$else$false$endif$,
  h1-page: $if(theme.headings.level1StartsPage)$true$else$false$endif$,
  title-align: $theme.titleBlock.align$,
  title-bar: $if(theme.titleBlock.accentBar)$true$else$false$endif$,
  title-page: $if(theme.titleBlock.separatePage)$true$else$false$endif$,
  code-size: $theme.code.sizePt$pt,
  code-numbers: $if(theme.code.lineNumbers)$true$else$false$endif$,
  code-bg: rgb("$theme.code.background$"), table-style: "$theme.tables.style$",
  text-color: rgb("$theme.colors.text$"), heading-color: rgb("$theme.colors.heading$"),
  link-color: rgb("$theme.colors.link$"), accent: rgb("$theme.colors.accent$"),
)
#let emoji-font = if "$theme.emoji$" == "color" { "Noto Color Emoji" } else { "Noto Emoji" }
#let cjk-fonts = if "$lang$" == "ja" { ("Noto Sans JP", "Noto Sans SC") } else { ("Noto Sans SC", "Noto Sans JP") }
#let fallback-fonts = ("Libertinus Math", "IBM Plex Mono", "Libertinus Serif") + cjk-fonts + (emoji-font,)
#let emoji-run = regex("(?:(?:[\\p{Emoji_Presentation}\u{26A0}]|\\p{Emoji}\u{FE0F})[\\p{Emoji_Modifier}\u{FE0F}\u{200D}\u{20E3}\u{2640}\u{2642}\u{E0020}-\u{E007F}]*)+")
#show emoji-run: set text(font: emoji-font)
#let druckreif-ja(body) = context {
  let current = if type(text.font) == array { text.font.first() } else { text.font }
  text(lang: "ja", font: (current, "Noto Sans JP") + fallback-fonts, body)
}
#let muted = theme.text-color.lighten(40%)
#let hairline = 0.5pt + theme.text-color.lighten(60%)

#let running-title = [$if(title)$$title$$endif$]
#let plain(it) = if type(it) == str { it } else if it.has("text") { it.text } else if it.has("children") { it.children.map(plain).join("") } else if it.has("body") { plain(it.body) } else { " " }
#set document($if(title)$title: [$title$], $elseif(pdftitle)$title: [$pdftitle$], $endif$$if(author)$author: ($for(author)$plain([$author$]), $endfor$), $endif$)
#set text(font: (theme.body-font,) + fallback-fonts, size: theme.size, fill: theme.text-color,
  top-edge: 0.8em, bottom-edge: -0.2em$if(lang)$, lang: "$lang$"$if(region)$, region: "$region$"$endif$$else$, hyphenate: false$endif$)
$if(lang)$
#set text(hyphenate: theme.justify)
$endif$
#let leading = (theme.line-height - 1) * 1em
#set par(justify: theme.justify, leading: leading,
  spacing: if theme.indent { leading } else { leading + 0.65em },
  first-line-indent: if theme.indent { 1.3em } else { 0pt })

#let page-footer = context {
  let number = counter(page).display()
  set text(size: 0.85em, fill: muted, font: (theme.heading-font,) + fallback-fonts)
  if theme.two-sided and calc.even(here().page()) { align(left, number) } else { align(right, number) }
}
#let page-header = context {
  let page-number = here().page()
  if page-number == 1 { return }
  let on-page = query(heading.where(level: 1)).filter(h => h.location().page() == page-number)
  if theme.h1-page and on-page.len() > 0 { return }
  let before = query(heading.where(level: 1)).filter(h => h.location().page() <= page-number)
  let section = if before.len() > 0 { before.last().body } else { [] }
  set text(size: 0.82em, fill: muted, font: (theme.heading-font,) + fallback-fonts)
  if theme.two-sided and calc.even(page-number) [#running-title #h(1fr)] else if theme.two-sided [#h(1fr) #section] else [#running-title #h(1fr) #section]
}
#set page(width: theme.width, height: theme.height, footer: page-footer, header: page-header, binding: left,
  margin: if theme.two-sided {
    (top: theme.top, bottom: theme.bottom, inside: theme.inside, outside: theme.outside)
  } else {
    (top: theme.top, bottom: theme.bottom, left: theme.inside, right: theme.outside)
  })

#let heading-number(..levels) = {
  let used = levels.pos()
  while used.len() > 1 and used.first() == 0 { used = used.slice(1) }
  numbering("1.1", ..used)
}
#set heading(numbering: if theme.numbered { heading-number } else { none })
#show heading: it => {
  let size = theme.size * calc.pow(theme.scale, calc.max(4 - it.level, 0))
  if it.level == 1 and theme.h1-page { pagebreak(weak: true) }
  set text(font: (theme.heading-font,) + fallback-fonts, size: size, fill: theme.heading-color, weight: "bold", hyphenate: false)
  set par(justify: false, leading: 0.2em, first-line-indent: 0pt)
  block(above: theme.size * 1.9, below: theme.size * 1.05, sticky: true, {
    if it.numbering != none and it.level <= 3 { counter(heading).display(it.numbering); h(0.7em) }
    it.body
  })
}

#show link: set text(fill: theme.link-color)
#show math.equation: set text(font: ("Libertinus Math",), top-edge: "cap-height", bottom-edge: "baseline")
#show math.equation.where(block: true): set block(above: 1.3em, below: 1.3em)
#show raw: set text(font: (theme.code-font,) + fallback-fonts, size: 1.25em * (theme.code-size / theme.size))
#set raw(theme: "druckreif.tmTheme")
#let breakable-run(it) = it.text.clusters().join(sym.zws)
#show raw: it => { show regex("[^\s\u{200b}]{40,}"): breakable-run; it }
#show raw.where(block: true): it => block(width: 100%, fill: theme.code-bg, inset: (x: 8pt, y: 7pt), radius: 2pt, breakable: it.lines.len() > 15, above: 1.3em, below: 1.3em, {
  set par(justify: false, leading: 0.35em, first-line-indent: 0pt)
  let digits = str(it.lines.len()).len()
  if theme.code-numbers and it.lines.len() > 1 {
    grid(columns: (digits * 0.6em + 0.2em, 1fr), column-gutter: 1em, row-gutter: 0.35em,
      ..it.lines.map(l => (align(right, text(fill: muted, str(l.number))), l.body)).flatten())
  } else { it }
})

#set table(inset: (x: 6pt, y: 4.5pt), stroke: if theme.table-style == "grid" { hairline } else { none },
  fill: if theme.table-style == "striped" { (_, y) => if y > 0 and calc.even(y) { theme.code-bg } } else if theme.table-style == "header" { (_, y) => if y == 0 { theme.accent.lighten(88%) } } else { none })
#set table.hline(stroke: if theme.table-style == "header" { none } else { 0.6pt + theme.text-color })
#show table: it => { show raw: it => { show regex("[^\s\u{200b}]{18,}"): breakable-run; it }; it }
#show table: set par(justify: false, leading: 0.35em, first-line-indent: 0pt)
#show table: set text(size: 0.92em, hyphenate: false)
#show table.cell.where(y: 0): set text(weight: "bold")
#show figure.where(kind: table): set block(breakable: true)
#show figure.where(kind: table): it => block(above: 1.5em, below: 1.5em, breakable: true, it.body)
#let outer-rule = if theme.table-style in ("grid", "header") { none } else { 0.9pt + theme.text-color }
#let bottom-rule = if theme.table-style == "header" { hairline } else { outer-rule }
#show table: it => block(stroke: (top: outer-rule, bottom: bottom-rule), breakable: true, it)
#show figure.where(kind: image): set figure.caption(position: bottom)
#show figure.where(kind: image): set block(above: 1.6em, below: 1.6em)
#show figure.caption: set text(size: 0.88em, fill: muted)
#show figure.caption: set par(justify: false, first-line-indent: 0pt)
#show quote.where(block: true): it => block(inset: (left: 1.2em, right: 1.2em), above: 1.2em, below: 1.2em, { set text(style: "italic"); it.body })
#show list: set block(above: 0.8em, below: 0.8em) if theme.indent
#show enum: set block(above: 0.8em, below: 0.8em) if theme.indent
#set list(indent: 0.4em, body-indent: 0.6em)
#set enum(indent: 0.4em, body-indent: 0.6em)
#set footnote.entry(separator: line(length: 25%, stroke: hairline))

#let horizontalRule = align(center, line(length: 30%, stroke: hairline))
#let divider() = horizontalRule
#let druckreif-check(done) = box(width: 0.8em, height: 0.8em, baseline: 0.05em, radius: 1pt, stroke: 0.7pt + theme.text-color, {
  if done { place(center + horizon, curve(stroke: 1.1pt + theme.accent, curve.move((0em, 0.22em)), curve.line((0.17em, 0.4em)), curve.line((0.5em, 0em)))) }
}) + h(0.25em)
#let alert-colors = (note: rgb("0B5CAD"), tip: rgb("1A7F37"), important: rgb("8250DF"), warning: rgb("9A6700"), caution: rgb("CF222E"))
#let druckreif-alert(kind, body) = block(width: 100%, above: 1.4em, below: 1.4em, inset: (left: 11pt, y: 4pt, right: 4pt), breakable: true,
  stroke: (left: 2.5pt + alert-colors.at(kind)), {
    set par(first-line-indent: 0pt)
    block(below: 0.6em, sticky: true, text(font: (theme.heading-font,) + fallback-fonts, weight: "bold", fill: alert-colors.at(kind), upper(kind.first()) + kind.slice(1)))
    body
  })

$for(attachments)$
#pdf.attach("$attachments.name$", read("$attachments.path$", encoding: none))
$endfor$
$if(title)$
#block(width: 100%, below: 2.6em, {
  set align(theme.title-align)
  set par(first-line-indent: 0pt, justify: false, spacing: 0.9em)
  if theme.title-page { v(28%) }
  if theme.title-bar { block(below: 1.4em, rect(width: 16mm, height: 1.4mm, fill: theme.accent)) }
  text(font: (theme.heading-font,) + fallback-fonts, size: theme.size * calc.pow(theme.scale, 4) * 1.1, weight: "bold", fill: theme.heading-color, hyphenate: false)[$title$]
$if(subtitle)$
  parbreak()
  text(size: 1.2em, fill: muted)[$subtitle$]
$endif$
$if(author)$
  parbreak()
  text(size: 1.05em)[$for(author)$$author$$sep$, $endfor$]
$endif$
$if(date)$
  parbreak()
  text(fill: muted)[$date$]
$endif$
})
#if theme.title-page { pagebreak() }
$endif$
$if(toc)$
#show outline: set par(first-line-indent: 0pt)
#outline(depth: 3, indent: auto)
#if theme.h1-page { pagebreak(weak: true) } else { v(1.5em) }
$endif$

$body$
