# Decisions

Why druckreif works the way it does. For the exact rules, see the [specification](specification.md).

Each entry says what we chose, what else was possible, and why. If you want to change one of these decisions, open an issue with what is different now. If you make a new one, add it here.

## Foundation

### Go as the language

- **Alternatives:** Python, Rust, Kotlin and Elixir. The same tool was written in all five and had to pass the same tests with identical pages.
- **Why:** one small program without a runtime, builds in seconds, and little code. Rust was equally fast, but needed more code and a much slower build. The others need a runtime and start more slowly.

| | Go | Python | Rust | Kotlin | Elixir |
|---|--:|--:|--:|--:|--:|
| Lines of code | 994 | 621 | 1423 | 1163 | 1358 |
| Clean build | 2.5 s | none | 56 s | 6 to 9 s | 5 s |
| Start | 6 ms | 79 ms | 5 ms | 79 ms | 129 ms |
| One page with Typst | 147 ms | 213 ms | 160 ms | 249 ms | 341 ms |
| Memory at start | 9 MB | 25 MB | 2 MB | 60 MB | 85 MB |

Measured in December 2026 on an Apple M4 Pro, for the command line only.

- **What else we learned:** Pandoc and Typst do most of the work, so the language hardly matters for long documents. Writing the tool again also uncovered security holes in the first version. No language prevented unsafe paths or ZIP bombs by itself.

### Pandoc for reading Markdown

- **Alternatives:** smaller parsers such as goldmark or cmark-gfm, or the Typst package cmarker.
- **Why:** none of them covers everything druckreif needs: Typst and LaTeX output, formulas for both, and filters for the security checks. We compared them by their features, not in a test.
- **Price:** about 190 MB in the Docker image, and its GPL license requires us to publish its source with every release. It always runs as a separate program.

### Typst by default, LaTeX as an option

- **Alternatives:** only one of the two.
- **Why Typst:** more than ten times faster for one page (0.15 instead of 1.9 seconds), works offline without preparation, prints color emoji, and needs fewer workarounds.
- **Why LaTeX stays:** some people prefer its typesetting. It is only for documents you trust, see [LaTeX is off for foreign documents](#latex-is-off-for-foreign-documents).

## Documents

### Only Markdown, no HTML or LaTeX inside

- **Alternatives:** pass both through, as Pandoc can.
- **Why:** documents can come from strangers, and raw LaTeX can read files. Formulas only accept a list of known commands for the same reason. It also keeps the result the same with both backends.

### Title, author and language are optional

- **Alternatives:** a required header or a separate settings file.
- **Why:** a plain Markdown file should just work. A missing language is estimated from the text, because it controls hyphenation. If that fails, it is English, with a message.

### Never replace a PDF without asking

- **Alternatives:** overwrite silently, as many tools do.
- **Why:** the default output is next to the input, where an older PDF may already be. `--force` is there for scripts. Questions only come with `--interactive`, so that nothing hangs in a script or container.

## Design

### Themes are data, not templates

- **Alternatives:** let users bring their own Typst or LaTeX templates.
- **Why:** a template is code and could do anything. A theme is checked against a schema first, so a mistake gives a clear message, and one theme works with both backends.

### Five themes that look clearly different

- **Why:** the first versions of `technical` and `modern` were too similar. `technical` now looks like an engineering manual (monospaced headings, full table grid, green), `modern` like a product document. `modern` is the default, because it reads well on screen and on paper.

### Emoji in color, decided by the theme

- **Alternatives:** black and white everywhere, which is also all that LaTeX can do.
- **Why:** in technical documents, red and green carry meaning, as in ✅ and ❌. The two book-like themes, `classic-book` and `academic`, stay black and white.

### Fonts are downloaded, not in git

- **Alternatives:** keep them in the repository, or use a package manager.
- **Why:** they are 40 MB. Fontsource is made for websites, and system packages do not pin versions. A small script downloads each font from a fixed address and checks its checksum.

## Security

### LaTeX is off for foreign documents

- **Why:** Tectonic contains an old PNG library with known vulnerabilities, so a prepared image could attack the program. That is why the Docker image has no LaTeX, and the servers need `--allow-latex`.
- **Lesson:** in December 2026, a document could also run LaTeX commands through invisible characters. That is fixed and has a test, but do not use `--backend latex` with commits before "Fix LaTeX injection through emoji selectors".
- **Typst had a similar hole:** the language of a code block could contain Typst code. It could only read files in the temporary folder of the same run, because Typst cannot leave it. Fixed with a test in "Fix Typst injection through the code block language".

### One small Docker image

- **Alternatives:** we first had four images: Go and Rust, each with and without LaTeX.
- **Why:** the language made no real difference, and LaTeX brought the vulnerable library. The image has no operating system or shell and does not run as root. The start script also cuts off the network and limits memory to 512 MB.

### Temporary files

- **Rule:** druckreif only deletes files that it created itself in the same run, never by name or age.
- **Why:** a folder with a similar name could belong to another program, or to a second druckreif that is still working. **Price:** if the program is killed hard, its folder stays behind.

## Systems

### Windows with Typst only, and without the server

- **Alternatives:** only WSL, or everything as on the other systems.
- **Why:** the command line and local MCP are what people use on their own computer. Tectonic and the server were never tested on Windows. Both work there with WSL, and the server also with Docker.
- **Price:** ending a tool with all its children needs its own code on Windows, and only GitHub Actions runs all its tests.

## Servers

### Links that expire

- **Alternatives:** send the PDF through the assistant, or keep it for longer.
- **Why:** assistants handle links better than large files, and short storage keeps private documents private. A link works for 15 minutes and can have a password. After 10 wrong passwords, the PDF is deleted, so that nobody can keep guessing.

### One access token for everyone

- **Alternatives:** one token for each person.
- **Why:** it is enough for one person or a small team, and simple to run. **Limit:** you cannot block a single person, so this is not made for a public service. The rate limit counts per client address.

### No HTTPS of its own

- **Why:** a proxy such as Caddy does this better and renews certificates by itself. Without a token, druckreif only listens on the own computer.

## Project

### Renovate instead of Dependabot

- **Alternatives:** Dependabot, which we had first. It is built into GitHub, but does not know Pandoc, Typst, Tectonic, the fonts and the scanners.
- **Why our own workflow:** a new version also needs new checksums, and the free Renovate app does not run scripts. The workflow may only run `tools/update_pins.py`.
- **Why our own GitHub App:** the token of GitHub Actions cannot change workflows, and a personal token could push to `main` without a pull request, like its owner. The app cannot, and its token only works for an hour.
- **Price:** the app has to be created once, and its private key is a secret of the GitHub project.
- **Rule:** nothing is merged automatically, because a new version can change the layout.

### The libraries of Pandoc come from its build plan

- **Alternatives:** the names in the program, which we used first.
- **Why:** the program does not name all of its libraries. About 40 were missing, so the published source and the security scan were incomplete. Now the package manager of Haskell calculates the same selection as for the official program, and the result has to contain every library that the program names.
- **Price:** `make licenses` needs Docker, so Renovate cannot run it.

### A rebuilt git history

- **Why:** the first repository contained all five languages. The history here was rebuilt from its real commits, with their dates, but only with the Go version. Small follow-up commits were combined. Each commit builds, but only the newest state was fully tested again.
