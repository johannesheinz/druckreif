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
| `python3 tools/check_updates.py` | Looks for new releases of Pandoc, Typst and Tectonic |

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

## Automatic checks

- **Every pull request and every push to `main`:** GitHub Actions runs `make test` and `make docker-test` on Linux.
- **Every week:** `make scan` fails if the image has a vulnerability that is not in `tools/accepted_findings.txt`. A second check fails if Pandoc, Typst or Tectonic have a new release.
- **Dependabot** opens pull requests for Go modules, base images and GitHub actions.

**Update Pandoc, Typst or Tectonic by hand:** change the version, addresses and checksums in `docker/tools.json` (Tectonic: `tests/tools.json`), the version in `cmd/druckreif/tools.go` and the guides, and for Typst also in `tools/scan.py`. Then run all tests and look at the samples.

## Publish a release

1. Check that `main` is ready: the last checks passed, and nothing is open in the [release checklist](docker-release-checklist.md).
2. Choose the version: a new last number for fixes, a new middle number for features, and a new first number if existing use breaks.
3. Push a tag: `git tag -a v1.0.0 -m "druckreif 1.0.0" && git push origin v1.0.0`

GitHub Actions then runs all tests and the scan, and only if they pass, it publishes:

- the program for macOS and Linux, each for arm64 and amd64, with checksums
- the image `ghcr.io/OWNER/druckreif` for arm64 and amd64, with the version and as `latest`
- the list of contents (SBOM) of the image, and the source of Pandoc, which its license requires
- signatures. Check a download with `gh attestation verify FILE --repo OWNER/REPOSITORY`

If a step fails, the release stays a hidden draft. Delete the draft and fix the problem. If the image was not published yet, you can use the version again, otherwise take the next one.

To try the packing on your computer: `make release-files VERSION=1.0.0`.

## Common problems

- **A test document changed?** `python3 tests/build_documents.py` builds the ZIP files again.
- **Tests pass, but does it look right?** Run `make samples` and look at the PDFs. Tests do not see a bad layout.
- **The versions in Python, Rust, Kotlin and Elixir** and the language comparison are in git under the tag `five-languages`.

Before the image is published, see the [release checklist](docker-release-checklist.md).
