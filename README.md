# druckreif

Turns Markdown into print-quality PDFs, on your own computer or your own server.

*druckreif* is German for "ready to print". Say **DROOK-rife**: "oo" as in "book", and "rife" rhymes with "life".

![A page in the theme modern](docs/themes/modern.png)

## Quick start

You need [Go](https://go.dev), Python 3, Pandoc 3.15 and Typst 0.15.1. On a Mac: `brew install go pandoc typst`.

```bash
make setup                   # once: downloads 40 MB of fonts, builds and checks everything
build/druckreif README.md    # writes README.pdf next to it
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

New here? Start with the command line. All guides use the same program, so the options and results are the same everywhere.

## Good to know

- **Input:** a `.md`, `.markdown` or `.txt` file, or a ZIP with a Markdown file and its images.
- **Content:** tables, code, formulas, footnotes, images, emoji, and Latin, Greek, Cyrillic, Chinese and Japanese text. HTML inside Markdown is rejected.
- **Privacy:** rendering needs no internet, and nothing is sent anywhere.
- The exact rules are in the [specification](docs/specification.md).

## License

MIT, see [LICENSE](LICENSE). Fonts and programs in the Docker image have their own licenses, see the [third-party notices](THIRD-PARTY-NOTICES.md).
