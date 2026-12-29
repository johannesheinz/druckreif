# druckreif

Turns Markdown into print-quality PDFs, on your own computer or your own server.

*druckreif* is German for "ready to print". Say **DROOK-rife**: "oo" as in "book", and "rife" rhymes with "life".

![A page in the theme modern](docs/themes/modern.png)

## Quick start

You need [Go](https://go.dev), Python 3, Pandoc 3.15 and Typst 0.15.1. On a Mac: `brew install go pandoc typst`.

```bash
make setup                                            # once: downloads 40 MB of fonts, builds and checks everything
build/druckreif tests/documents/valid/one-pager.md    # writes one-pager.pdf next to it
```

## What do you want to do?

| I want to... | Guide |
|---|---|
| Turn a file into a PDF on my computer | [Command line](docs/command-line.md) |
| Do that without installing anything but Docker | [Docker](docs/docker.md) |
| Let my AI assistant create PDFs | [AI assistants](docs/ai-assistants.md) |
| Create PDFs from another program, or run a server for my team | [Server](docs/server.md) |
| Change how the PDF looks | [Themes](docs/themes.md) |
| Report a problem or contribute | [Contributing](CONTRIBUTING.md) |
| Work on the code | [Development](docs/development.md) |
| Understand why it works this way | [Decisions](docs/decisions.md) |

New here? Start with the command line. All guides use the same program, so the options and results are the same everywhere.

## How it works

Three programs work together. **druckreif** is in charge: it checks your document and calls the other two. **Pandoc** understands Markdown and translates it. **Typst** draws the pages. The arrows show the files that are passed on.

```mermaid
flowchart TD
    input(["<b>Your document</b>"]):::file
    check["<b>1. druckreif</b><br/>unpacks and checks"]:::own
    parse["<b>2. Pandoc</b><br/>reads the Markdown"]:::pandoc
    prepare["<b>3. druckreif</b><br/>adds language, images"]:::own
    fill["<b>4. Pandoc</b><br/>applies the design"]:::pandoc
    typst["<b>5. Typst</b><br/>draws the pages"]:::engine
    tectonic["<b>5. Tectonic</b><br/>draws the pages"]:::option
    pdf(["<b>Your PDF</b>"]):::file
    theme(["Theme<br/>and template"]):::file
    fonts(["Fonts"]):::file
    packages(["Fonts and<br/>LaTeX packages"]):::file

    input -->|"notes.md or notes.zip"| check
    check -->|"input.md"| parse
    parse -->|"parsed.json"| prepare
    prepare -->|"document.json<br/>and images"| fill
    theme --> fill
    fonts --> typst
    fill -->|"main.typ"| typst
    fill -.->|"main.tex<br/>(only with --backend latex)"| tectonic
    packages -.-> tectonic
    typst -->|"main.pdf"| pdf
    tectonic -.->|"main.pdf"| pdf

    classDef own fill:#3B4CCA,stroke:#3B4CCA,color:#FFFFFF
    classDef pandoc fill:#DCE9E2,stroke:#2A7F62,color:#1C2330
    classDef engine fill:#FBE3C8,stroke:#B4640A,color:#1C2330
    classDef option fill:#FFFFFF,stroke:#B4640A,color:#1C2330,stroke-dasharray:5 4
    classDef file fill:#FFFFFF,stroke:#8A93A6,color:#1C2330
```

1. **druckreif** unpacks a ZIP safely and checks the theme.
2. **Pandoc** reads the Markdown. HTML and other unsafe content is rejected here.
3. **druckreif** adds missing details, such as the language, and checks and copies the images.
4. **Pandoc** combines the text with the template and the theme, and writes it in the language of the next program.
5. **Typst** turns that into the PDF, with the fonts included.

**The dashed path is optional:** with `--backend latex`, **Tectonic**, a compact LaTeX program, takes the place of Typst. Use it only with documents and images you trust, see [LaTeX](docs/command-line.md#latex). It is not in the Docker image.

The files between the steps are in a temporary folder on your computer, which is deleted at the end. The command line, the server and AI assistants all use this same path.

## Good to know

- **Input:** a `.md`, `.markdown` or `.txt` file, or a ZIP with a Markdown file and its images.
- **Content:** tables, code, formulas, footnotes, images, emoji, and Latin, Greek, Cyrillic, Chinese and Japanese text. HTML inside Markdown is rejected.
- **Privacy:** rendering needs no internet, and nothing is sent anywhere.
- The exact rules are in the [specification](docs/specification.md).

## License

MIT, see [LICENSE](LICENSE). Fonts and programs in the Docker image have their own licenses, see the [third-party notices](THIRD-PARTY-NOTICES.md).
