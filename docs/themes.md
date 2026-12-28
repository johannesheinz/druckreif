# Themes

**Use this** to change how the PDF looks. Choose a theme with `--theme NAME`. The pictures show the same document in every theme.

## `modern` (default)

Airy, with an accent color. For screen and print.

![Modern](themes/modern.png)

## `technical`

Dense, with monospaced headings, line numbers and grid tables. For manuals and API docs.

![Technical](themes/technical.png)

## `minimal`

One typeface, black, and a touch of red.

![Minimal](themes/minimal.png)

## `academic`

Justified serif text and a centered title. For papers and reports.

![Academic](themes/academic.png)

## `classic-book`

A title page, warm serifs and wide margins. For long reads.

![Classic Book](themes/classic-book.png)

## Your own theme

A theme is a small JSON file. Copy a [built-in one](../assets/themes) and change it:

```bash
cp assets/themes/modern.json my-theme.json
druckreif notes.md --theme ./my-theme.json
```

| Setting | Values |
|---|---|
| `page.size` | `a4`, `a5`, `b5`, `letter`, or `{"width": "170mm", "height": "240mm"}` |
| `page.twoSided`, `page.bindingOffset` | Mirrored margins and extra space for binding |
| `fonts.body` | `Inter`, `Source Serif 4`, `Libertinus Serif`, `IBM Plex Sans`, `IBM Plex Serif` |
| `fonts.heading` | The same, and `Inter Display` or `IBM Plex Mono` |
| `text.align`, `text.paragraphStyle` | `left` or `justify`; `space` or `indent` |
| `headings.numbered`, `headings.level1StartsPage` | `true` or `false` |
| `titleBlock.separatePage` | `true` for a title page |
| `tables.style` | `header`, `grid`, `striped` or `rules` |
| `code.lineNumbers` | `true` or `false` |
| `colors.*` | Colors such as `#3B4CCA` |
| `emoji` | `color` or `monochrome` |

The [schema](../assets/theme.schema.json) lists every setting and its limits.

## Common problems

- **Exit code 4** means that the theme is invalid. All settings are required, unknown ones are errors, and other fonts are not possible.
- **A theme file is not found:** write `./my-theme.json`, not just `my-theme`, which would be a built-in name.
- **LaTeX** always prints emoji in black and white.
