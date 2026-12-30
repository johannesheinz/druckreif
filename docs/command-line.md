# Command line

**Use this** to turn files on your computer into PDFs. To avoid installing the tools, use [Docker](docker.md) instead.

## Setup

You need Pandoc 3.15 and Typst 0.15.1. On a Mac: `brew install pandoc typst`. Then choose one way:

**Download it** from the [releases](https://github.com/johannesheinz/druckreif/releases). There is one archive each for macOS and Linux, for `arm64` (Apple chips) and `amd64` (Intel and AMD). For Windows, see [below](#windows).

```bash
tar -xzf druckreif-*.tar.gz && cd druckreif-*/
export PATH="$PWD:$PATH"    # so that "druckreif" works in every folder of this terminal
druckreif doctor --backend typst
```

**Or build it yourself.** This also needs [Go](https://go.dev) and Python 3. In the project folder:

```bash
make setup
export PATH="$PWD/build:$PATH"
```

## Windows

Unpack the Windows ZIP from the [releases](https://github.com/johannesheinz/druckreif/releases), for example to `C:\Tools\druckreif`. Then, in PowerShell:

```powershell
winget install --exact --id JohnMacFarlane.Pandoc --version 3.15
winget install --exact --id Typst.Typst --version 0.15.1
# Open a new window, so that Windows finds both programs. Then:
$env:Path = "C:\Tools\druckreif;$env:Path"    # for this window only
druckreif doctor
druckreif notes.md
```

The command line and the [local AI assistant](ai-assistants.md#local) work as on the other systems, with two differences:

- **No LaTeX and no server.** For these, use the Linux version in WSL. The server also runs with [Docker](docker.md).
- The settings file is `%USERPROFILE%\.config\druckreif\config.json`.

## Examples

```bash
druckreif notes.md                             # writes notes.pdf next to it
druckreif notes.md --force                     # replaces an existing notes.pdf
druckreif notes.md --theme technical --toc     # another look, with a table of contents
druckreif report.zip --output /tmp/report.pdf
```

| Option | Meaning |
|---|---|
| `--output FILE.pdf` | Where to write the PDF. Default: next to the input |
| `--force` | Replace an existing PDF |
| `--interactive` | Ask before replacing a PDF, and ask for title, author, date and language |
| `--theme NAME` or `FILE.json` | `modern` (default), `technical`, `minimal`, `academic`, `classic-book` or [your own](themes.md) |
| `--toc` | Add a table of contents |
| `--title`, `--author`, `--date`, `--lang` | Override the values in the document |
| `--backend latex` | Use LaTeX instead of Typst, see below |

## Title, author and language

All of them are optional. Put them at the top of the document:

```markdown
---
title: Platform Handbook
author: Documentation Team
date: January 2027
lang: en
toc: true
---
```

- Without `lang`, the language is estimated from the text. It controls hyphenation and quotation marks. Japanese and Chinese documents need `lang: ja` or `lang: zh`.
- Set your usual author and language once in `~/.config/druckreif/config.json`: `{"author": "Your Name", "lang": "en"}`.

## Images

- Images must be PNG or JPEG, in the folder of the document or below it: `![Caption](images/plan.png){width=60%}`
- **In a ZIP:** the document is `document.md`, or the only `.md` file at the top level. Files in `attachments/` are embedded in the PDF.
- `<!-- pagebreak -->` starts a new page.

## LaTeX

Typst is faster and prints color emoji. LaTeX is there if you prefer its typesetting. It needs Tectonic 0.17.0 and one download:

```bash
druckreif doctor --backend latex
druckreif notes.md --backend latex
```

**Only use LaTeX with files and images you trust.** Tectonic contains an old PNG library with known vulnerabilities, so a prepared image could attack your computer.

## Common problems

| Message | What to do |
|---|---|
| `output already exists` | Add `--force`, or `--interactive` to be asked |
| `raw html is not supported` | Replace the HTML with Markdown. Only `<br>` and comments are allowed |
| `image not found` | The path starts at the folder of the document |
| `pandoc must be version ...` | `druckreif doctor` checks for the tested versions. Others may work on the command line, but the result can differ |
| `cannot find the assets folder` | The program was moved out of its folder. Set `DRUCKREIF_HOME` to that folder |
| Windows warns about an unknown publisher | The program is not signed. If you trust the download, choose "More info" and "Run anyway" |
| macOS says that it cannot check the program | The program is not registered with Apple. If you trust the download, run `xattr -dr com.apple.quarantine .` in its folder |

Every kind of error has its own [exit code](specification.md#exit-codes) for scripts.
