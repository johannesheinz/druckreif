# druckreif

Turns Markdown (a `.md`, `.markdown` or `.txt` file, or a ZIP) into print-quality PDFs. The same tool is built in Go, Python, Rust, Kotlin and Elixir to compare the languages. Go is the reference for behavior. All five work. Results are in `docs/language-comparison.md`. The folder is still called `mdprint`, the old name.

The specification is `mdprint-project-context.md`. Read it before changing behavior, and update it when a decision changes.

## Layout

- `shared/`: templates, Lua filters, themes, fonts, word lists. Used by every language version.
- `implementations/<language>/`: only the CLI, ZIP safety, validation, subprocesses, limits and errors.
- `spec/theme.schema.json`: every theme must match it, including the built-in ones.
- `corpus/`: test inputs. `corpus/build.py` creates the ZIPs; never edit those by hand.
- `conformance/`: black-box tests that every language version must pass. Cases are in `corpus/cases.json`.
- `bruno/`: requests for the HTTP API and the hosted MCP server, for the Bruno app. Keep them in line with the API.
- `docker/`: four images (Go and Rust, each full and Typst only), the wrapper `docker/druckreif` and `docker/test.py`. Tools are pinned in `docker/tools.json`.
- `samples/`: generated PDFs and pictures. Never edit them by hand. Only `samples/preview/*.png` is in git.
- `shared/fonts/`: not in git. `scripts/fetch_fonts.py` downloads the files listed in `shared/fonts.json`.

## Commands

Run from the repository root.

```bash
python3 scripts/fetch_fonts.py                                       # once: downloads the fonts
(cd implementations/go && go vet ./... && go build -o druckreif .)
implementations/go/druckreif doctor                                  # once: checks tools, downloads LaTeX packages
python3 conformance/run.py implementations/go/druckreif              # all cases, both backends
python3 conformance/run.py implementations/go/druckreif --backend typst --filter unicode
python3 conformance/servers.py implementations/go/druckreif          # HTTP API and MCP, only Go has them so far
docker buildx bake --file docker/docker-bake.hcl                     # all four Docker images
python3 docker/test.py                                               # tests the images, needs the build above
python3 docker/scan.py                                               # SBOM and vulnerability scan of the images
python3 samples/build.py implementations/go/druckreif                # sample PDFs, comparisons, theme pictures
```

## Rules

- Pre-release with one developer: finished work goes straight to `main`. Parallel language versions may start in their own branch and worktree.
- Shared files (`shared/`, `spec/`, `corpus/`, `conformance/`) change only on `main`, because every language version depends on them.
- Never run Homebrew installs. List the packages and the reasons, and the user installs them.
- Rendering fixes belong in `shared/`, not in one language version.
- Change both templates (`druckreif.typ` and `druckreif.tex`) together, then look at the rendered pages. Passing tests do not prove a good layout.
- Every bug fix and feature gets a case in `corpus/cases.json`.
- Input is untrusted: no raw HTML or LaTeX, no remote images, no paths outside the input folder. LaTeX math only allows listed commands, because it could read files otherwise.
- Themes are data, never template code, and only use fonts listed in `shared/fonts.json`.
- Never guess silently. Unclear input is an error with the matching exit code: 2 usage, 3 input, 4 theme, 5 dependency, 6 render, 7 limit.
- A new font needs an entry with a pinned URL and SHA-256 in `shared/fonts.json`, its license in `licenses/` and an entry in `THIRD-PARTY-NOTICES.md`.

## Pitfalls

- Tool versions are pinned in two places: `doctor` in every language version and `docker/tools.json`. Change them together.
- Defaults: backend `typst`, theme `modern`, output next to the input, language `en` if the estimate fails.
- Typst is the default backend. LaTeX prints emoji in black and white because XeTeX has no color font support.
- Tectonic's LaTeX packages are from 2021-22, so newer package options are missing.
- Japanese and Chinese documents need `lang: ja` or `lang: zh`; the language estimate does not cover them.
