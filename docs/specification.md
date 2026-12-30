# Specification

The exact rules of druckreif. For instructions, see the guides in the [README](../README.md).

## Goal

-   A focused engine that turns Markdown into PDFs. Print quality comes first,
    reading on screen second.
-   For developers and technical writers.
-   One rendering path behind three thin interfaces: command line, HTTP API
    and MCP.
-   Open source under the MIT license.

Not planned: citations and bibliographies, a web editor, a publishing
platform, raw HTML or LaTeX in documents, and images inside MCP arguments.

## Systems

-   macOS and Linux (arm64 and amd64): everything.
-   Windows (amd64): command line with Typst, and local MCP. `serve` and
    `--backend latex` end with exit code 2, because they are not tested
    there. `doctor` checks Typst only.
-   On Windows, local MCP rejects paths on another drive or server before it
    opens them, because opening a network path would log in there.
-   A tool that takes too long is ended together with all programs that it
    started, on every system.

## Input

Either a Markdown file or a ZIP archive.

-   **`.md`, `.markdown` or `.txt` file:** read as Markdown. Images may only
    be read from the file's own folder and its subfolders.
-   **ZIP archive:** `document.md` in the archive root. If it is missing, the
    only `.md` file in the root is used. No candidate, or several, is an
    error. Files in `attachments/` are embedded in the PDF as attachments.
-   Limits: 50 MiB input, 200 MiB unpacked, 1000 files.

``` text
document.zip
├── document.md
├── images/
│   └── diagram.png
└── attachments/
    └── data.csv
```

## Title, author, date and language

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
common-word lists in `assets/languages.json` for en, de, fr, es, it, pt,
nl, sv, da, nb and ru. The best match is used only if the text has at least 20
words, at least 15% of them are in the list, and the best language has 20%
more hits than the second. Otherwise `en` is used. The CLI prints the
estimate or the fallback on stderr.

The CLI asks questions only with `--interactive`: for metadata, and before
it overwrites a file. Without that flag it never prompts, so scripts,
Docker and MCP cannot hang.

## Markdown

Pandoc reader: `gfm+attributes+implicit_figures+smart`.

-   From GFM: pipe tables, task lists, strikethrough, footnotes, alerts,
    autolinks, fenced code, and math with `$...$` and `$$...$$`.
-   `attributes` adds image sizes such as `{width=50%}`. Other key-value
    attributes are ignored, because Pandoc would turn some of them into
    Typst code.
-   The language of a code block may contain letters, digits and `_+#.-`.
    Any other language is ignored, and the code is printed without
    highlighting.
-   Footnotes may contain several paragraphs and code, also in headings,
    tables, links and alerts. LaTeX prints the mark of a footnote in struck
    text after that text.
-   Images in the metadata are rejected.
-   `implicit_figures` turns an image alone in a paragraph into a figure
    with a caption.
-   `smart` turns straight quotes and `--` into typographic ones, using the
    quotation marks of the document language.
-   `<!-- pagebreak -->` on its own starts a new page. Other HTML comments
    are ignored, and `<br>` is a line break. All other HTML is rejected.
-   Math accepts only the commands listed in `assets/filters/validate.lua`,
    because LaTeX math could otherwise read files.
-   Chinese and Japanese should set `lang`, because the language estimate
    does not cover them. Korean is not supported yet.
-   Images must be PNG or JPEG. SVG is not supported yet. An image that is
    used several times is copied only once, however its path is written.
-   Relative links to other files are printed as plain text.
-   A table of contents is generated on request (`--toc` or `toc: true`).
-   Citations and bibliographies are not supported.
-   Messages replace control characters (except newline and tab), because
    they can quote the document and could rewrite the terminal.
-   Raw HTML and raw LaTeX are rejected with exit code 3. Disabling
    Pandoc's `raw_html` extension is not enough: Pandoc 3.15 still emits
    raw HTML nodes from the GFM reader, so a filter must reject them.

## Command line

``` bash
druckreif document.md    # writes document.pdf next to the input
druckreif document.md --theme technical --backend typst --output other.pdf
druckreif document.zip --theme ./my-theme.json --backend latex --output document.pdf
druckreif doctor
druckreif --version
```

-   `--backend` is `typst` unless `latex` is given.
-   `--theme` takes a built-in name or a path to a JSON file. If it is
    absent, `modern` is used.
-   `--output` is optional. Without it, the PDF gets the name of the input
    with the ending `.pdf`, in the same folder. An empty value is an
    error.
-   If the output file already exists, `--force` overwrites it without
    asking. `--interactive` asks, and only `y` or `yes` overwrites.
    Without either flag, or with any other answer, the run ends with exit code
    2 before rendering and the file stays as it is.
-   `doctor` checks that the external tools exist in the pinned versions.
    With `--backend`, it checks only what that backend needs.
-   Errors go to stderr. A failed run leaves no partial PDF behind.

### Exit codes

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
    until they expire, the server stops or the password was wrong 10 times; a
    full storage rejects new files and keeps the old ones. A download that
    has started is finished. If the program is killed (`kill -9`, power loss), its folder stays in
    the temporary folder of the system.
-   The log has time, method, path, status and duration, never names,
    options, messages or result IDs.

## MCP

Both servers have two tools: `list_themes` and `render_document`. Errors are
tool errors with the message and exit code of the command line.

**Local:** `druckreif mcp [--folder DIR] [--allow-latex]` speaks
MCP on stdin and stdout.

-   `render_document` takes `path` or `markdown`, and optionally `output`,
    `replace` and the options of the command line. It returns the path of
    the PDF.
-   All files must be inside the folder (default: the current one), after
    links are resolved. The output must end with `.pdf`.
-   An existing PDF is only replaced with `replace`.
-   LaTeX needs `--allow-latex`, as in the server, because the assistant may
    render documents from other people.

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

## Rendering

-   Pandoc reads the Markdown, Lua filters check and adapt it, and Typst or
    Tectonic creates the PDF.
-   Typst is the default. LaTeX is optional and always means Tectonic, which
    is based on XeTeX. Packages that need LuaLaTeX do not work.
-   There is one template per backend. Change both together.
-   Code highlighting is the same for all themes and both backends: bold
    keywords and function names, italic comments. The colors are in
    `assets/highlighting/`.

## Themes

-   A theme is data, never template code. The five built-in themes use the
    same format as custom ones.
-   It is checked against `assets/theme.schema.json` before rendering. Unknown
    fields and values out of range are errors (exit code 4).
-   It may only use the fonts in `assets/fonts.json`.
-   `emoji` is `color` or `monochrome`. LaTeX always prints emoji in black and
    white, because XeTeX cannot use color fonts.
-   Noto fonts are the fallback for Chinese, Japanese and emoji in all themes.

## Security

Documents and archives are untrusted input.

-   Unsafe ZIP entries are rejected: paths outside the archive, links, and
    archives that unpack to too much data.
-   Every job has its own temporary folder, which is deleted afterwards.
-   No remote images, no paths outside the input folder, no raw HTML or LaTeX.
-   Math accepts only listed commands.
-   Tools have a time limit. Memory limits come from the Docker container.
-   Tools, fonts and base images are pinned by version and checksum.
-   The Docker image has no LaTeX, because Tectonic contains an old PNG
    library with known vulnerabilities.

## Licenses

druckreif itself is under the MIT license. This is a working baseline, not
legal advice.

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
-   For Typst, include Apache-2.0 license and applicable NOTICE
    material.
-   When redistributing OFL fonts, include the OFL and preserve required
    notices; comply with Reserved Font Name conditions where applicable.
-   Generated PDFs are not automatically subject to the licenses of the
    tools used to create them. Check font embedding terms and any
    content-specific licensing separately.
-   Maintain a `THIRD-PARTY-NOTICES.md` and a `licenses/` directory.
-   Generate and review a software bill of materials / license report
    for release artifacts. `tools/scan.py` does this for the Docker image.
-   Re-check the actual versions and transitive dependencies included in
    every release. Do not rely solely on the top-level project's
    license.
