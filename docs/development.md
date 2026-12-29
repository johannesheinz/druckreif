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
| `python3 tools/update_pins.py "Typst"` | Completes an update of a font or program, see [updates](#updates) |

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

- **Every pull request and every push to `main`:** GitHub Actions runs `make test` and `make docker-test` on Linux. On Windows, it runs the Go tests, all documents with Typst, and the local MCP server.
- **Every week:** `make scan` fails if the image has a vulnerability that is not in `tools/accepted_findings.txt`.
- **Every week:** Renovate looks for new versions, see [updates](#updates).

## Updates

Renovate opens pull requests for new versions, a week after their release. Security updates of Go modules do not wait. The rules are in `renovate.json`. The issue "Dependency Dashboard" lists everything that Renovate found.

| What | Where it is pinned |
|---|---|
| Fonts | `assets/fonts.json` |
| Pandoc and Typst | `docker/tools.json` |
| Tectonic | `tests/tools.json` |
| Scanners | `tools/scan.py` |
| Go modules, base images, GitHub actions | `go.mod`, `docker/Dockerfile`, `.github/workflows/` |

For fonts and programs, Renovate only changes the `version`. Then `tools/update_pins.py` adds the checksums and writes the version into the program, the guides and the [third-party notices](../THIRD-PARTY-NOTICES.md).

**Before you merge a font, Pandoc, Typst or Tectonic:** run `make samples` and look at the pages. Install the same version on your computer, because druckreif only accepts the pinned one.

**Two pull requests are in conflict?** This is normal, because some of them change the same line. After you merge one, start the workflow "Renovate" by hand, and it builds the other one again.

**Update one by hand:** change its `version` in the JSON file and run `python3 tools/update_pins.py "NAME"`.

**Not updated by Renovate:** Noto Emoji, the black and white one. Its source has no releases. Look for changes in [google/fonts](https://github.com/google/fonts/commits/main/ofl/notoemoji) and change the version and the address by hand.

**Set it up once:** create a fine-grained access token for this repository only, with write access to contents, pull requests, issues, commit statuses and workflows, and read access to Dependabot alerts. Save it as the secret `RENOVATE_TOKEN` of the GitHub project. When it expires, the workflow "Renovate" fails.

## Publish a release

1. Check that `main` is ready: the last checks passed, and nothing is open in the [release checklist](docker-release-checklist.md).
2. Choose the version: a new last number for fixes, a new middle number for features, and a new first number if existing use breaks.
3. Push a tag: `git tag -a v1.0.0 -m "druckreif 1.0.0" && git push origin v1.0.0`

GitHub Actions then runs all tests and the scan, and only if they pass, it publishes:

- the program for macOS and Linux, each for arm64 and amd64, and for Windows on amd64, with checksums
- the image `ghcr.io/OWNER/druckreif` for arm64 and amd64, with the version and as `latest`
- the list of contents (SBOM) of the image, and the source of Pandoc, which its license requires
- signatures. Check a download with `gh attestation verify FILE --repo OWNER/REPOSITORY`

If a step fails, the release stays a hidden draft. Delete the draft and fix the problem. If the image was not published yet, you can use the version again, otherwise take the next one.

To try the packing on your computer: `make release-files VERSION=1.0.0`.

## Windows

Code that differs is in `process_unix.go` and `process_windows.go`. After a change there, check on any computer that it still compiles: `GOOS=windows go vet ./...`. Only GitHub Actions runs the Windows tests.

## Common problems

- **A test document changed?** `python3 tests/build_documents.py` builds the ZIP files again.
- **Tests pass, but does it look right?** Run `make samples` and look at the PDFs. Tests do not see a bad layout.

Before the image is published, see the [release checklist](docker-release-checklist.md).
