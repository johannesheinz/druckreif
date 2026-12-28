# Development

**Use this** to change druckreif itself.

## Setup

You need everything from the [command line](command-line.md#setup) guide, and for the tests also Tectonic 0.17.0, Poppler and qpdf. On a Mac: `brew install tectonic poppler qpdf`. Then:

```bash
make setup
build/druckreif doctor    # also downloads the LaTeX packages once
make test
```

## Commands

| Command | What it does |
|---|---|
| `make build` | Builds `build/druckreif` |
| `make test` | Go tests, all test documents with both backends, and the servers |
| `make docker-test` | Builds and tests the Docker image |
| `make samples` | Renders sample PDFs to `build/samples`, with Typst and LaTeX side by side in `compare/`, and the pictures in `docs/themes` |
| `make scan` | Lists the contents of the image and its known vulnerabilities in `build/scan` |
| `make clean` | Deletes `build` |

For a single test: `python3 tests/cli.py build/druckreif --backend typst --filter unicode`.

## Folders

| Folder | Content |
|---|---|
| `cmd/druckreif/` | The Go program: options, ZIP safety, limits, HTTP and MCP |
| `assets/` | What the program needs to run: templates, filters, themes, fonts |
| `tests/` | Tests, `cases.json`, and the test documents |
| `tools/` | Scripts for fonts, samples and the security scan |
| `docker/` | Image, start script and server configuration |
| `bruno/` | Example requests for the server |
| `docs/` | These guides and the theme pictures |
| `licenses/` | License texts of the fonts |
| `build/` | Everything that is generated. Not in git |

## How it works

```text
Markdown or ZIP -> check and unpack (Go) -> parse and validate (Pandoc, validate.lua)
                -> apply theme (render.lua, druckreif.typ or druckreif.tex) -> PDF (Typst or Tectonic)
```

The command line, the server and MCP all use this one path.

## Common problems

- **A test document changed?** `python3 tests/build_documents.py` builds the ZIP files again.
- **Tests pass, but does it look right?** Run `make samples` and look at the PDFs. Tests do not see a bad layout.
- **The versions in Python, Rust, Kotlin and Elixir** and the language comparison are in git under the tag `five-languages`.

Before the image is published, see the [release checklist](docker-release-checklist.md).
