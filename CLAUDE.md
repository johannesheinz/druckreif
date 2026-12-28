# druckreif

Turns Markdown (a `.md`, `.markdown` or `.txt` file, or a ZIP) into print-quality PDFs. One Go program with a command line, an HTTP API and MCP servers. The folder is still called `mdprint`, the old name.

The rules are in `docs/specification.md`. Read it before changing behavior, and update it when a decision changes. The folders are explained in `docs/development.md`.

## Commands

Run from the repository root. `make` lists all of them.

```bash
make setup          # once: fonts, build, tool check
make test           # Go tests, all documents with both backends, servers
make docker-test    # builds and tests the Docker image
make samples        # sample PDFs in build/samples, theme pictures in docs/themes
make scan           # SBOM and vulnerability scan of the image
python3 tests/cli.py build/druckreif --backend typst --filter unicode    # single tests
```

## Rules

- Pre-release with one developer: finished work of the maintainer goes straight to `main`. `CONTRIBUTING.md` is for everyone else.
- Never run Homebrew installs. List the packages and the reasons, and the user installs them.
- Everything generated goes to `build/`. Only `docs/themes/*.png` is in git; never edit it by hand.
- Change both templates (`druckreif.typ` and `druckreif.tex`) together, then look at the rendered pages. Passing tests do not prove a good layout.
- Every bug fix and feature gets a case in `tests/cases.json`, or a test in `tests/servers.py`.
- `tests/build_documents.py` creates the ZIP files; never edit those by hand.
- Input is untrusted: no raw HTML or LaTeX, no remote images, no paths outside the input folder. LaTeX math only allows listed commands, because it could read files otherwise.
- LaTeX stays out of the Docker image and needs `--allow-latex` in `serve` and `mcp`, because Tectonic contains a vulnerable PNG library.
- Themes are data, never template code, and only use fonts listed in `assets/fonts.json`.
- Never guess silently. Unclear input is an error with the matching exit code: 2 usage, 3 input, 4 theme, 5 dependency, 6 render, 7 limit.
- A new font needs an entry with a pinned URL and SHA-256 in `assets/fonts.json`, its license in `licenses/` and an entry in `THIRD-PARTY-NOTICES.md`.
- The guides in `docs/` are split by use case. Keep their structure: when to use it, setup, example, common problems. Keep `bruno/` in line with the API.

## Pitfalls

- Pandoc, Typst and Tectonic are pinned in several places, see "Automatic checks" in `docs/development.md`. Change them together.
- GitHub actions are pinned by commit. Test workflow changes with actionlint.
- Defaults: backend `typst`, theme `modern`, output next to the input, language `en` if the estimate fails.
- LaTeX prints emoji in black and white because XeTeX has no color font support.
- Tectonic's LaTeX packages are from 2021-22, so newer package options are missing.
- Japanese and Chinese documents need `lang: ja` or `lang: zh`; the language estimate does not cover them.
- The Python, Rust, Kotlin and Elixir versions are only in the tag `five-languages`.
