# Third-party notices

## Fonts

`scripts/fetch_fonts.py` downloads these fonts. They are not in this repository, but published packages and Docker images that contain them must include the license texts.

| Fonts | Version | License |
|---|---|---|
| Source Serif 4 | 4.005 | [SIL OFL 1.1](licenses/SourceSerif4-OFL.md) |
| Libertinus Serif, Libertinus Math | 7.051 | [SIL OFL 1.1](licenses/Libertinus-OFL.txt) |
| IBM Plex Sans | 1.3.6 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |
| IBM Plex Serif | 2.0.0 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |
| Inter, Inter Display | 4.1 | [SIL OFL 1.1](licenses/Inter-OFL.txt) |
| Noto Sans SC, Noto Sans JP | 2.004 | [SIL OFL 1.1](licenses/NotoSansCJK-OFL.txt) |
| Noto Color Emoji | 2.057 | [SIL OFL 1.1](licenses/NotoColorEmoji-OFL.txt) |
| Noto Emoji | 3.002 | [SIL OFL 1.1](licenses/NotoEmoji-OFL.txt) |
| IBM Plex Mono | 2.5.0 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |

The font files are unmodified. Two Source Serif 4 files were renamed: `SourceSerif4-It.otf` to `SourceSerif4-Italic.otf`, and `SourceSerif4-BoldIt.otf` to `SourceSerif4-BoldItalic.otf`.

## Used, but not included

Pandoc, Typst, Tectonic and the LaTeX packages that Tectonic downloads are installed separately. The Go version also uses the module `github.com/santhosh-tekuri/jsonschema/v6` and its dependencies; their notices must be added before binaries are published.
