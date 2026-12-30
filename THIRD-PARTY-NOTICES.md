# Third-party notices

## Fonts

`tools/fetch_fonts.py` downloads these fonts. They are not in this repository, but published packages and Docker images that contain them must include the license texts.

| Fonts | Version | License |
|---|---|---|
| Source Serif 4 | 4.005 | [SIL OFL 1.1](licenses/SourceSerif4-OFL.md) |
| Libertinus Serif, Libertinus Math | 7.051 | [SIL OFL 1.1](licenses/Libertinus-OFL.txt) |
| IBM Plex Sans | 1.3.6 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |
| IBM Plex Serif | 2.0.0 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |
| Inter, Inter Display | 4.1 | [SIL OFL 1.1](licenses/Inter-OFL.txt) |
| Noto Sans CJK (Noto Sans SC, Noto Sans JP) | 2.004 | [SIL OFL 1.1](licenses/NotoSansCJK-OFL.txt) |
| Noto Color Emoji | 2026-09-24-unicode18_0 | [SIL OFL 1.1](licenses/NotoColorEmoji-OFL.txt) |
| Noto Emoji | 3.002 | [SIL OFL 1.1](licenses/NotoEmoji-OFL.txt) |
| IBM Plex Mono | 2.5.0 | [SIL OFL 1.1](licenses/IBMPlex-OFL.txt) |

The font files are unmodified. Two Source Serif 4 files were renamed: `SourceSerif4-It.otf` to `SourceSerif4-Italic.otf`, and `SourceSerif4-BoldIt.otf` to `SourceSerif4-BoldItalic.otf`.

## Programs

This repository does not contain them. The Docker image contains the unmodified official builds of the first two, pinned in `docker/tools.json`, with the license texts in `/licenses`.

| Program | License | Source | In the image |
|---|---|---|---|
| Pandoc 3.15 | GPL-2.0-or-later | [jgm/pandoc, tag 3.15](https://github.com/jgm/pandoc/tree/3.15) | yes |
| Typst 0.15.1 | Apache-2.0 | [typst/typst, tag v0.15.1](https://github.com/typst/typst/tree/v0.15.1) | yes |
| Tectonic 0.17.0 | MIT | [tectonic-typesetting/tectonic, tag tectonic@0.17.0](https://github.com/tectonic-typesetting/tectonic/tree/tectonic%400.17.0) | no |

## Libraries in Pandoc and Typst

Both programs contain hundreds of libraries. They are listed with their licenses and license texts in two files, [in the project](https://github.com/johannesheinz/druckreif/tree/main/docker/licenses) and in `/licenses` of the image. Pandoc also contains GMP (LGPL-3.0-or-later or GPL-2.0-or-later).

## Libraries in the Go program

All of them are listed in `go.mod`. The Docker build collects their license texts in `/licenses/go-packages`.

## Source of Pandoc

Every release has the file `pandoc-VERSION-source.tar` with the source of Pandoc, its Haskell libraries, the compiler libraries and GMP. `tools/pandoc_source.py` collects it. The steps to build Pandoc are in `linux/make_artifacts.sh` of its source.
