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

## Docker

The images contain everything, so only Docker is needed. Build them once from the repository root; the full images also download the LaTeX packages, which takes a few minutes.

```bash
docker buildx bake --file docker/docker-bake.hcl    # all four images
docker/druckreif document.md                        # writes document.pdf next to the input
DRUCKREIF_IMAGE=druckreif-rust-typst docker/druckreif document.md
```

| Image | Backends | Size (arm64) |
|---|---|--:|
| `druckreif-golang` (default) | Typst and LaTeX | 360 MB |
| `druckreif-rust` | Typst and LaTeX | 364 MB |
| `druckreif-golang-typst` | Typst | 284 MB |
| `druckreif-rust-typst` | Typst | 288 MB |

`docker/druckreif` runs the image as your user, without network, with a read-only file system, and with 512 MB of memory (change it with `DRUCKREIF_MEMORY`). The container only sees the current folder and your `druckreif` config folder, so all files must be below the current folder. A plain `docker run --rm -v "$PWD:/work" druckreif-golang document.md` also works, but without these limits, and on Linux user 65532 must be allowed to write to the folder.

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
python3 docker/test.py    # all four images
```

## More

- [Project context and specification](mdprint-project-context.md)
- Sample PDFs: `python3 samples/build.py implementations/go/druckreif` renders them into `samples/`, with Typst and LaTeX side by side in `samples/compare/`
- [Third-party notices](THIRD-PARTY-NOTICES.md)
- [Open items before the Docker images become public](docs/docker-release-checklist.md)

## License

MIT, see [LICENSE](LICENSE). The fonts are downloaded separately and are under the SIL Open Font License. The Docker images also contain programs under other licenses, including Pandoc (GPL); see the [third-party notices](THIRD-PARTY-NOTICES.md).
