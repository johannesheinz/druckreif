# druckreif

Turns Markdown (a file or a ZIP) into print-quality PDFs. One Go program with a command line, an HTTP API and MCP servers.

- `docs/specification.md`: the exact rules. Read it before changing behavior, and update it with every change.
- `docs/development.md`: folders, commands, automatic checks, updates of pinned tools.
- `docs/decisions.md`: why it is built this way. Read it before proposing something different, and add new decisions.
- `CONTRIBUTING.md`: rules for tests, layout, errors, dependencies and commits. They apply here too.

## Commands

```bash
make setup          # once: fonts, build, tool check
make test           # Go tests, all documents with both backends, servers
make docker-test    # builds and tests the Docker image
make samples        # sample PDFs in build/samples, theme pictures in docs/themes
python3 tests/cli.py build/druckreif --backend typst --filter unicode    # single tests
```

## Rules

- `main` is always releasable. Work on a branch and merge through a pull request with passing checks.
- Never edit generated files by hand: `build/`, `docs/themes/*.png` (`make samples`), ZIP files in `tests/documents/` (`tests/build_documents.py`).
- Passing tests do not prove a good layout. Look at the rendered pages.
- LaTeX stays out of the Docker image and needs `--allow-latex` in `serve` and `mcp`, because Tectonic contains a vulnerable PNG library.
- Themes are data, never template code.
- A new font needs a pinned version, URL and SHA-256 in `assets/fonts.json`, its license in `licenses/` and an entry in `THIRD-PARTY-NOTICES.md`.
- The guides in `docs/` are split by use case: when to use it, setup, example, common problems. Keep that structure, and keep `bruno/` in line with the API.

## Pitfalls

- Versions of fonts, Pandoc, Typst and Tectonic come from the JSON files. Change them there and run `tools/update_pins.py`, see "Updates" in `docs/development.md`.
- GitHub actions are pinned by commit. Check workflow changes with actionlint.
- XeTeX has no color font support, so LaTeX prints emoji in black and white.
- Tectonic's LaTeX packages are from 2021-22, so newer package options are missing.
- The language estimate does not cover Japanese and Chinese. Those documents need `lang: ja` or `lang: zh`.
