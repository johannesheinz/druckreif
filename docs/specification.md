# druckreif --- Project Context

## Product goal

Build a lightweight, reusable Markdown-to-PDF print engine.

-   Print quality is the primary objective; screen readability is also
    important.
-   This is a focused document-rendering engine, **not** a website or a
    full publishing platform.
-   The product should support API-first use and an MCP server, with
    local usage also available.
-   Name: `druckreif` (German for "ready to print").
-   Open source under the MIT license. No paid product is planned.
-   Target audience: developers and technical writers.
-   Learning goal: build the same tool in Go, Python, Rust, Kotlin and
    Elixir to compare the languages.

## Product interfaces and deployment

Use one rendering core with multiple ways to access it:

1.  **Hosted service**
    -   HTTP API for submitting documents and retrieving generated PDFs.
    -   Hosted MCP interface for agent integrations.
2.  **Self-hosted Docker**
    -   Run the same API/rendering service locally or on a private
        server.
3.  **Local CLI**
    -   Installable command-line tool.
    -   A local MCP server can be started by the CLI (for example, an
        `mcp` subcommand).

Keep the interfaces thin. They should call the same rendering pipeline
rather than implement separate rendering logic.

## Document input and assets

Accept either a plain Markdown file or a ZIP archive.

-   **Plain `.md`, `.markdown` or `.txt` file:** read as Markdown. Images
    may only be read from the file's own folder and its subfolders.
-   **ZIP archive:** the standard package for documents with assets.

Use a ZIP archive as the standard document package. This avoids
cumbersome multipart uploads for every image and attachment.

Suggested package structure:

``` text
document.zip
├── document.md
├── images/
│   ├── diagram.png
│   └── photo.jpg
└── attachments/
```

Decisions:

-   Markdown is the primary document format.
-   Images and other local assets are referenced using relative paths
    from the Markdown file.
-   The service accepts one ZIP upload through the HTTP API.
-   Do not use base64-encoded images embedded in Markdown as the normal
    asset-transfer mechanism.
-   For hosted MCP, do not pass large binary assets through MCP tool
    arguments. Upload the ZIP through the HTTP API, obtain an
    upload/document identifier, and pass that identifier to the MCP
    rendering tool.
-   For local MCP, local file access may be supported, provided the MCP
    server and client share the relevant filesystem context and paths
    are constrained safely.
-   External image URLs are optional, not the default. If supported,
    fetching must be explicitly controlled to prevent SSRF and
    non-reproducible output.

Main file in a ZIP: `document.md` in the archive root. If it is missing,
the only `.md` file in the root is used. No candidate, or several, is an
error. Files in `attachments/` are embedded in the PDF as attachments.

### Document metadata

Title, author, language and date are all optional, and so is the YAML
header. Rendering never fails because metadata is missing.

Each field is taken from the first source that has it:

1.  CLI flag (`--title`, `--author`, `--lang`, `--date`)
2.  YAML header in the Markdown file
3.  User configuration (`~/.config/druckreif/config.json`), for `author`
    and `lang` only
4.  For `lang` only: the estimate, then `en`

| Field | Used for | If missing |
|---|---|---|
| `title` | Title block, running header, PDF metadata | No title block; the first level-1 heading is used for the PDF metadata |
| `author` | Title block, PDF metadata | Omitted |
| `date` | Title block | Omitted |
| `lang` | Hyphenation, quotes, generated labels, PDF metadata | Estimated from the text; if unclear, English |

Language estimate: the prose (without code and math) is compared with the
common-word lists in `shared/languages.json` for en, de, fr, es, it, pt,
nl, sv, da, nb and ru. The best match is used only if the text has at least 20
words, at least 15% of them are in the list, and the best language has 20%
more hits than the second. Otherwise `en` is used. The CLI prints the
estimate or the fallback on stderr.

The CLI asks questions only with `--interactive`: for metadata, and before
it overwrites a file. Without that flag it never prompts, so scripts,
Docker and MCP cannot hang.

### CLI contract

``` bash
druckreif document.md    # writes document.pdf next to the input
druckreif document.md --theme technical --backend typst --output other.pdf
druckreif document.zip --theme ./my-theme.json --backend latex --output document.pdf
druckreif doctor
```

-   `--backend` is `typst` unless `latex` is given.
-   `--theme` takes a built-in name or a path to a JSON file. If it is
    absent, `modern` is used.
-   `--output` is optional. Without it, the PDF gets the name of the input
    with the ending `.pdf`, in the same folder. An empty value is an
    error.
-   If the output file already exists, `--force` overwrites it without
    asking. `--interactive` asks, and only `y` or `yes` overwrites.
    Without either flag, or with any other answer, the run ends with exit code 2 before rendering
    and the file stays as it is.
-   `doctor` checks that the external tools exist in the pinned versions.
    With `--backend`, it checks only what that backend needs.
-   Errors go to stderr. A failed run leaves no partial PDF behind.

| Exit code | Meaning |
|---|---|
| 0 | Success |
| 2 | Wrong command-line usage |
| 3 | Invalid or unsafe input |
| 4 | Invalid theme |
| 5 | External tool missing or wrong version |
| 6 | Rendering failed |
| 7 | Time, memory or size limit exceeded, or a tool was killed |

## HTTP API

``` bash
druckreif serve [--listen HOST:PORT] [--parallel N] [--keep-seconds N] [--public-url URL] [--allow-latex]
                [--rate-limit N] [--trust-proxy]
```

Status: the Go version has it. The other languages follow.

| Request | Answer |
|---|---|
| `POST /v1/render` | The PDF |
| `GET /v1/themes` | Names and descriptions of the built-in themes |
| `POST /v1/documents` | Stores a document for the hosted MCP server, returns `documentId` and `expires` |
| `GET /v1/results/ID` | A PDF that the hosted MCP server made, no token needed, but the password if it has one |
| `GET /health` | `200` if the server runs, no token needed |

-   `/v1/render` takes a form (`multipart/form-data`). `document` is a
    `.md`, `.markdown`, `.txt` or `.zip` file. Optional: `theme` or
    `themeFile`, `backend`, `title`, `author`, `lang`, `date`, `toc`
    (`true` or `false`). Unknown and repeated fields are errors.
-   `theme` is only a name. File names of the client never become paths.
-   Messages such as the language estimate are sent as `Druckreif-Notice`
    headers. The user configuration is not read.
-   Errors are JSON: `message`, and `exitCode` if the command line has a
    matching one. Status: usage 400, input and theme 422, limit 413,
    dependency and rendering 500. Without a match: 401 no valid token,
    403 foreign host or web page, 404 unknown or expired, 408 slow upload,
    429 too many requests, 503 busy or full.
-   One document is rendered at a time unless `--parallel` allows more. Four
    more may wait. After that, the answer is 503 with `Retry-After`.
-   Uploads up to 50 MiB, within two minutes.
-   Rate limit: `--rate-limit` requests per minute for each client address,
    also for links and wrong tokens, but not for `/health`. Without the
    option, it is 60 if a token is set, and off if not. 0 switches it off.
    The answer is 429 with `Retry-After`. IPv6 addresses count per /64
    network.
-   `--trust-proxy` takes the client address from the last entry of
    `X-Forwarded-For`. Only use it behind a proxy that sets this header,
    because clients could otherwise invent addresses.
-   Default address: `127.0.0.1:8080`. If other computers can reach the
    address, `DRUCKREIF_TOKEN` (at least 16 characters) is required.
    Clients send it as `Authorization: Bearer ...`. There is no HTTPS; a
    proxy in front must add it.
-   Without a token, only requests to local host names are answered, so that
    web pages cannot use the server. Requests from other web pages are
    always rejected.
-   LaTeX needs `--allow-latex`, because Tectonic contains an old PNG
    library with known vulnerabilities.
-   Files are deleted after the answer. Clean-up only removes folders that
    the running program created itself, never by name or age. Links work
    until they expire, the server stops or the password was wrong 10 times; a full storage rejects new
    files and keeps the old ones. A download that has started is finished.
    If the program is killed (`kill -9`, power loss), its folder stays in
    the temporary folder of the system.
-   The log has time, method, path,
    status and duration, never names, options, messages or result IDs.

## MCP

Both servers have two tools: `list_themes` and `render_document`. Errors are
tool errors with the message and exit code of the command line.

**Local:** `druckreif mcp [--folder DIR]` speaks MCP on stdin and stdout.

-   `render_document` takes `path` or `markdown`, and optionally `output`,
    `replace` and the options of the command line. It returns the path of
    the PDF.
-   All files must be inside the folder (default: the current one), after
    links are resolved. The output must end with `.pdf`.
-   An existing PDF is only replaced with `replace`.
-   LaTeX is allowed, as on the command line.

**Hosted:** `/mcp` of `druckreif serve` (Streamable HTTP without sessions).

-   `render_document` takes `markdown`, or the `documentId` of an upload to
    `/v1/documents`. It has no access to files on the server.
-   It returns a link to the PDF with a random ID. Whoever has the link can
    open it, without the token. The link starts with `--public-url`, or with
    the address of the request.
-   `password` (8 to 200 characters) protects the link. Browsers ask for it
    (HTTP Basic authentication, any user name). After 10 wrong passwords,
    the PDF is deleted. The password is never logged.
-   Uploads and PDFs are deleted after 15 minutes (`--keep-seconds`). At
    most 100 MiB are stored.

## Markdown and document model

-   Define and document a constrained, predictable Markdown dialect
    based on common GFM conventions.
-   Prefer standard Markdown constructs; do not require raw HTML.
-   Use Pandoc for Markdown parsing and conversion.
-   Use Pandoc's AST and Lua filters where custom document
    transformations are needed.
-   Treat exact GitHub Flavored Markdown compatibility as a testable
    requirement, not an assumption: define the supported subset and test
    it.

### Dialect

Pandoc reader: `gfm+attributes+implicit_figures+smart`.

-   From GFM: pipe tables, task lists, strikethrough, footnotes, alerts,
    autolinks, fenced code, and math with `$...$` and `$$...$$`.
-   `attributes` adds image sizes such as `{width=50%}`. Other key-value
    attributes are ignored, because Pandoc would turn some of them into
    Typst code.
-   Images in the metadata are rejected.
-   `implicit_figures` turns an image alone in a paragraph into a figure
    with a caption.
-   `smart` turns straight quotes and `--` into typographic ones, using the
    quotation marks of the document language.
-   `<!-- pagebreak -->` on its own starts a new page. Other HTML comments
    are ignored, and `<br>` is a line break. All other HTML is rejected.
-   Math accepts only the commands listed in `shared/filters/validate.lua`,
    because LaTeX math could otherwise read files.
-   Chinese and Japanese should set `lang`, because the language estimate
    does not cover them. Korean is not supported yet.
-   Images must be PNG or JPEG. SVG is not supported yet.
-   Relative links to other files are printed as plain text.
-   A table of contents is generated on request (`--toc` or `toc: true`).
-   Citations and bibliographies are not supported.
-   Messages replace control characters (except newline and tab), because
    they can quote the document and could rewrite the terminal.
-   Raw HTML and raw LaTeX are rejected with exit code 3. Disabling
    Pandoc's `raw_html` extension is not enough: Pandoc 3.15 still emits
    raw HTML nodes from the GFM reader, so a filter must reject them.

Expected content support includes:

-   Headings, paragraphs, emphasis, links and lists
-   Tables
-   Fenced code blocks with syntax highlighting
-   Images, captions and references
-   Block quotes
-   Page breaks and other explicitly documented print-oriented
    extensions, if required

## Rendering backends

Keep the rendering backend replaceable behind a stable internal
interface. Evaluate two rendering paths:

### Path A --- Pandoc + LaTeX + Tectonic

-   Use Pandoc to parse Markdown and produce LaTeX.
-   Use Tectonic as the LaTeX/XeTeX compilation engine rather than
    requiring a full TeX Live installation. "LaTeX backend" always means
    Tectonic in this project.
-   Tectonic is a Rust-based TeX engine/toolchain; this does **not**
    imply that the application itself must be written in Rust.
-   Account for Tectonic's XeTeX basis. Templates or packages that
    require LuaLaTeX are not automatically compatible.
-   Pin and control package/resource versions and caches for
    reproducible and reliable builds.

### Path B --- Pandoc + Typst

-   Use Pandoc to parse Markdown and emit Typst.
-   Use Typst as an independent typesetting engine, not as a LaTeX
    variant.
-   Implement Typst-specific templates; LaTeX templates are not portable
    to Typst.
-   Evaluate print typography, page layout, image handling, tables, code
    blocks and PDF output against the LaTeX/Tectonic path.

Decision (2026-12-28): Typst is the default backend. LaTeX stays available
with `--backend latex`. The original rule was:

Do not commit to one backend before comparing representative output from
both paths. Both paths should be evaluated using the same sample
documents and acceptance criteria.

## Themes and typography

Provide a small, curated set of themes rather than a large theme
marketplace.

Initial theme set:

1.  **Minimal / Swiss** --- restrained, clean layout and typography.
2.  **Classic Book** --- traditional book typography, suitable for
    long-form reading.
3.  **Technical / Developer** --- strong code presentation, tables and
    technical structure.
4.  **Academic** --- formal hierarchy and scholarly document
    conventions.
5.  **Modern** --- clean sans-serif layout with an accent color, for
    screen and print.

A theme is a data file, not template code. There is one template per
backend, and each theme only sets values such as fonts, sizes, colors and
margins. The five built-in themes use the same format as custom themes.

The `emoji` field of a theme is `color` or `monochrome`. Classic Book and
Academic use `monochrome`, the others `color`. LaTeX always prints emoji in
black and white, because XeTeX cannot use color fonts.

Code highlighting is the same for all themes and both backends: bold
keywords and function names, italic comments. The colors are defined in
`shared/highlighting/`.

Custom themes:

-   Passed with `--theme path/to/theme.json`.
-   Validated against `spec/theme.schema.json` before any rendering.
    Unknown fields and out-of-range values are errors (exit code 4).
-   May only use bundled fonts. They cannot contain Typst or LaTeX code.

Print layout requirements:

-   Print quality takes precedence over screen styling.
-   Support two-sided documents with mirrored inside/outside margins and
    a configurable binding offset.
-   Page dimensions and margins should be configurable.
-   Typography, spacing, heading hierarchy, captions, tables and code
    blocks should be consistent within each theme.

Font direction:

-   Prefer fonts with licenses that permit commercial use,
    redistribution and PDF embedding.
-   SIL Open Font License (OFL) fonts are preferred candidates.
-   Initial candidates:
    -   Source Serif 4 --- book and academic text.
    -   Libertinus --- book and academic text.
    -   IBM Plex --- technical documents and code-adjacent typography.
    -   Inter --- modern theme, with wide language and symbol coverage.
    -   Noto Sans SC, Noto Sans JP and Noto Emoji --- fallback for Chinese,
        Japanese and emoji in all themes.
    -   Noto Color Emoji --- color emoji, Typst only.
-   Verify the exact license and any reserved font names for every font
    version before bundling it.
-   Do not assume that a font being free to download permits
    redistribution of its font files.

## Licensing and product distribution

The project's own code is MIT-licensed. The licenses of bundled
third-party components must be respected.

-   **CLI:** does not bundle external tools at first. It requires pinned
    versions and checks them with `druckreif doctor`.
-   **Docker image:** bundles everything, so the distribution obligations
    below apply to it.

Relevant component licensing direction:

-   **Pandoc:** GPL-2.0-or-later.
-   **Eisvogel:** BSD-3-Clause.
-   **Tectonic:** MIT for the project; review licenses of bundled or
    downloaded dependencies and resources separately.
-   **Typst:** Apache-2.0.
-   **Fonts:** prefer SIL OFL fonts; verify each font's exact license.

Architecture and compliance decisions:

-   Invoke Pandoc as a separate executable process rather than linking
    it into the application as a library. Keep the process boundary
    clear.
-   A hosted service that runs these tools on its own servers and
    returns PDFs is generally not distributing the tools to users. GPL
    source-disclosure obligations are generally triggered by
    distribution, not merely by providing a network service. Reassess if
    the architecture or component licenses change.
-   Distributing a Docker image, CLI bundle or installer that contains
    third-party components is distribution. Include the applicable
    license texts, copyright notices and other required notices.
-   For Pandoc distribution, satisfy the applicable GPL requirements,
    including providing the corresponding source or a compliant
    offer/access mechanism as required by the license.
-   Preserve Eisvogel's BSD notices and disclaimer.
-   Preserve Tectonic's MIT notice and review notices/licenses for its
    dependencies.
-   For Typst, include Apache-2.0 license and applicable NOTICE
    material.
-   When redistributing OFL fonts, include the OFL and preserve required
    notices; comply with Reserved Font Name conditions where applicable.
-   Generated PDFs are not automatically subject to the licenses of the
    tools used to create them. Check font embedding terms and any
    content-specific licensing separately.
-   Maintain a `THIRD-PARTY-NOTICES.md` and a `licenses/` directory.
-   Generate and review a software bill of materials / license report
    for release artifacts. Candidate tools include ScanCode Toolkit and
    OSS Review Toolkit (ORT).
-   Re-check the actual versions and transitive dependencies included in
    every release. Do not rely solely on the top-level project's
    license.

Repository structure:

``` text
druckreif/
├── README.md
├── LICENSE
├── THIRD-PARTY-NOTICES.md
├── licenses/
├── spec/                 theme schema
├── shared/               used by all five implementations
│   ├── templates/        one per backend
│   ├── themes/           five built-in themes
│   ├── filters/
│   ├── fonts.json        pinned download list
│   └── fonts/            downloaded, not in git
├── scripts/              font download
├── samples/              theme pictures; sample PDFs are not in git
├── corpus/
│   ├── valid/
│   └── invalid/
├── conformance/          black-box tests, run against every implementation
└── implementations/
    ├── go/
    ├── python/
    ├── rust/
    ├── kotlin/
    └── elixir/
```

This is an engineering compliance baseline, not legal advice.

## Security, isolation and reproducibility

Treat uploaded documents and archives as untrusted input.

-   Reject ZIP path traversal and unsafe archive entries.
-   Extract each job into an isolated temporary working directory.
-   Constrain filesystem access; do not allow arbitrary local path reads
    in hosted rendering.
-   Do not fetch arbitrary external URLs by default.
-   Run rendering processes with resource, time and memory limits.
-   Avoid raw HTML and raw LaTeX in the supported input dialect unless
    explicitly enabled as a trusted mode.
-   Pin renderer, template, font and package versions where practical.
-   Keep output deterministic where practical; avoid uncontrolled
    runtime downloads.
-   Clean up temporary files and uploaded assets according to a
    documented retention policy.

## Implementation priorities

1.  Specify the dialect, metadata, CLI contract, theme schema and security
    rules.
2.  Build the test corpus: about 20 valid inputs and 15 hostile or invalid
    ones, as Markdown files and ZIP packages.
3.  Build the shared rendering parts: two templates, five themes, filters
    and fonts.
4.  Implement the CLI in Go with both backends. Safe ZIP extraction, raw
    content rejection, and time and size limits are part of this first
    version. Memory limits come from the Docker container.
5.  Review the first PDFs and set detailed acceptance criteria.
6.  Implement Python, Rust, Kotlin and Elixir against the same black-box
    tests.
7.  Compare the languages: code size, startup time, memory, packaging,
    error handling and safety.
8.  Add the HTTP API, the Docker image with full sandboxing and automated
    license reporting, then local and hosted MCP.

## Acceptance criteria for backend evaluation

These are the areas to look at. Measurable targets follow after the first
PDFs have been reviewed.

Use identical Markdown packages to compare both backends. Evaluate:

-   Typography and overall print quality
-   Two-sided page layout, mirrored margins and binding offset
-   Long documents, page breaks and heading behavior
-   Tables, code blocks and syntax highlighting
-   Images, captions, scaling and resolution
-   Unicode and OpenType font support
-   Build speed, memory use and container image size
-   Dependency management and offline/reproducible operation
-   Ease of maintaining the five themes

## Explicit non-goals

-   Citations and bibliographies
-   A full web-based document editor
-   A general-purpose publishing or book-production platform
-   Requiring users to upload each image separately
-   Embedding large binary assets in MCP JSON arguments
-   Committing to either Tectonic/LaTeX or Typst before a practical
    comparison
-   Requiring the application itself to be implemented in Rust
