# druckreif

Turns Markdown into print-quality PDFs.

*druckreif* is German for "ready to print". Say **DROOK-rife**: "oo" as in "book", and "rife" rhymes with "life". IPA: /ˈdʁʊkʁaɪ̯f/.

## Status

The [Go](implementations/go), [Python](implementations/python), [Rust](implementations/rust), [Kotlin](implementations/kotlin) and [Elixir](implementations/elixir) versions work with both backends: Typst (default) and LaTeX (Tectonic). All of them share the same templates, themes and tests. See the [language comparison](docs/language-comparison.md).

## Usage

Requires Pandoc 3.15, Typst 0.15.1, Tectonic 0.17.0 and Python 3.

```bash
python3 scripts/fetch_fonts.py    # downloads 40 MB of fonts once and checks them
cd implementations/go && go build -o druckreif .
./druckreif doctor    # checks the tools and downloads the LaTeX packages once
./druckreif document.md    # writes document.pdf next to the input
./druckreif document.md --theme technical --output other.pdf
./druckreif document.zip --backend latex --theme ./my-theme.json
```

The input is a `.md`, `.markdown`, `.txt` or `.zip` file. If the PDF already exists, `--force` replaces it and `--interactive` asks first. Without either, nothing is written and the exit code is 2. Without `--lang`, the language is estimated from the text, and English is used if that fails.

## Themes

The same [one-page document](corpus/valid/one-pager.md) in every theme. `modern` is the default.

### `modern`

![Modern: airy layout with an accent color](samples/preview/modern.png)

### `technical`

![Technical: dense, with monospaced headings and grid tables](samples/preview/technical.png)

### `minimal`

![Minimal: one typeface, black and a touch of red](samples/preview/minimal.png)

### `academic`

![Academic: justified serif text, centered title](samples/preview/academic.png)

### `classic-book`

![Classic Book: title page and warm serifs](samples/preview/classic-book.png)

### Your own theme

Pass a JSON file that follows the [theme schema](spec/theme.schema.json) with `--theme ./my-theme.json`. The [built-in themes](shared/themes) are good starting points.

## Tests

Requires Python 3, Poppler and qpdf.

```bash
python3 corpus/build.py
python3 conformance/run.py implementations/go/druckreif
```

## More

- [Project context and specification](mdprint-project-context.md)
- Sample PDFs: `python3 samples/build.py implementations/go/druckreif` renders them into `samples/`, with Typst and LaTeX side by side in `samples/compare/`
- [Third-party notices](THIRD-PARTY-NOTICES.md)

## License

MIT, see [LICENSE](LICENSE). The fonts are downloaded separately and are under the SIL Open Font License.
