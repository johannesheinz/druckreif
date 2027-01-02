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
| `make scan` | Lists the contents of the images and their known vulnerabilities in `build/scan` |
| `make licenses` | Collects the libraries of Pandoc and Typst with their licenses, after an [update](#updates) |
| `make clean` | Deletes `build` |
| `python3 tools/update_pins.py "Typst"` | Completes an update of a font or program, see [updates](#updates) |

For a single test: `python3 tests/cli.py build/druckreif --backend typst --filter unicode`.

## Folders

| Folder | Content |
|---|---|
| `cmd/druckreif/` | The Go program: options, ZIP safety, limits, HTTP and MCP |
| `assets/` | What the program needs to run: templates, filters, themes, fonts |
| `tests/` | Tests, `cases.json`, and the test documents |
| `tools/` | Scripts for fonts, samples, updates, releases and the security scan |
| `docker/` | Image, start script and server configuration |
| `bruno/` | Example requests for the server |
| `docs/` | These guides, the theme pictures and the logo |
| `licenses/` | License texts of the fonts. Those of Pandoc, Typst and their libraries are in `docker/licenses/` |
| `build/` | Everything that is generated. Not in git |

## How it works

```text
Markdown or ZIP -> check and unpack (Go) -> parse and validate (Pandoc, validate.lua)
                -> apply theme (render.lua, druckreif.typ or druckreif.tex) -> PDF (Typst or Tectonic)
```

The command line, the server and MCP all use this one path.

## Automatic checks

- **Every pull request and every push to `main`:** GitHub Actions runs `make test` and `make docker-test` on Linux. On Windows, it runs the Go tests, all documents with Typst, and the local MCP server.
- **Every week:** `make scan` fails if an image has a vulnerability that is not in `tools/accepted_findings.txt`.
- **Every week:** Renovate looks for new versions, see [updates](#updates).

## Updates

Renovate opens pull requests for new versions, a week after their release. Security updates of Go modules do not wait. The rules are in `renovate.json`. While updates are waiting, the issue "Dependency Dashboard" is open and lists everything that Renovate found.

| What | Where it is pinned |
|---|---|
| Fonts | `assets/fonts.json` |
| Pandoc and Typst | `docker/tools.json` |
| Tectonic | `tests/tools.json` |
| Scanners | `tools/scan.py` |
| Go modules, base images, GitHub actions | `go.mod`, `docker/Dockerfile`, `.github/workflows/` |

For fonts, programs and OSV-Scanner, Renovate only changes the version. Then `tools/update_pins.py` adds the checksums and writes the version into the program, the guides and the [third-party notices](../THIRD-PARTY-NOTICES.md).

**Before you merge a font, Pandoc, Typst or Tectonic:** run `make samples` and look at the pages. Install the same version on your computer, because druckreif only accepts the pinned one.

**Pandoc and Typst also need** `make licenses` on the branch of the pull request. The tests fail until you commit its result, because Renovate cannot run Docker.

**Two pull requests are in conflict?** This is normal, because some of them change the same line. After you merge one, start the workflow "Renovate" by hand, and it builds the other one again.

**Update one by hand:** change its `version` in the JSON file and run `python3 tools/update_pins.py "NAME"`.

**Not updated by Renovate:** Noto Emoji, the black and white one. Its source has no releases. Look for changes in [google/fonts](https://github.com/google/fonts/commits/main/ofl/notoemoji) and change the version and the address by hand.

**Set it up once:** Renovate works as your own GitHub App, so its pull requests come from a bot that cannot get around the protection of `main`.

1. [Create a GitHub App](https://github.com/settings/apps/new) without a webhook, that can only be installed on your account.
2. Give it write access to contents, pull requests, issues, commit statuses and workflows, and read access to checks and Dependabot alerts.
3. Install it on this repository only.
4. Save its client ID as the variable `RENOVATE_APP_CLIENT_ID` of the GitHub project, and a private key as the secret `RENOVATE_APP_PRIVATE_KEY`.

## Publish a release

1. Check that `main` is ready: the last checks passed, and nothing is open in the [release checklist](docker-release-checklist.md).
2. Choose the version: a new last number for fixes, a new middle number for features, and a new first number if existing use breaks.
3. After changes to the packing or the release workflow, start the workflow "Release" by hand. This is a rehearsal: it builds, scans and tries everything, but publishes nothing. The files are attached to the run for 5 days.
4. Push a tag: `git tag -a v1.0.0 -m "druckreif 1.0.0" && git push origin v1.0.0`

GitHub Actions then runs all tests and the scan, renders a document with the packed Windows program, and only if all of this works, it publishes:

- the program for macOS and Linux, each for arm64 and amd64, and for Windows on amd64, with checksums
- the image `ghcr.io/johannesheinz/druckreif` for arm64 and amd64, with the version and as `latest`
- the list of contents (SBOM) of both images, and the source of Pandoc, which its license requires
- signatures. Check a download with `gh attestation verify FILE --repo johannesheinz/druckreif`

If a step fails, the release stays a hidden draft. Delete the draft. If nothing in the project has to change, run the workflow again. Otherwise fix the problem and take the next version, because version tags are protected and cannot be moved.

To try the packing on your computer: `make release-files VERSION=1.0.0`.

## Windows

Code that differs is in `process_unix.go` and `process_windows.go`. After a change there, check on any computer that it still compiles: `GOOS=windows go vet ./...`. Only GitHub Actions runs the Windows tests.

## Common problems

- **A test document changed?** `python3 tests/build_documents.py` builds the ZIP files again.
- **Tests pass, but does it look right?** Run `make samples` and look at the PDFs. Tests do not see a bad layout.
