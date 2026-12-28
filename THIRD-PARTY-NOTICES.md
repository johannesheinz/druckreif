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

## Programs

This repository does not contain them. The Docker images do, with the license texts in `/licenses`.

| Program | License | Source | In the images |
|---|---|---|---|
| Pandoc 3.15 | GPL-2.0-or-later | [jgm/pandoc, tag 3.15](https://github.com/jgm/pandoc/tree/3.15) | all |
| Typst 0.15.1 | Apache-2.0 | [typst/typst, tag v0.15.1](https://github.com/typst/typst/tree/v0.15.1) | all |
| Tectonic 0.17.0 | MIT | [tectonic-typesetting/tectonic, tag tectonic@0.17.0](https://github.com/tectonic-typesetting/tectonic/tree/tectonic%400.17.0) | `druckreif-golang`, `druckreif-rust` |
| LaTeX packages from Tectonic's bundle | mostly LPPL-1.3c, others per package | [CTAN](https://ctan.org) | `druckreif-golang`, `druckreif-rust` |

The programs are the unmodified official builds, pinned in `docker/tools.json`.

## Libraries in the Go and Rust programs

The Go program uses `github.com/santhosh-tekuri/jsonschema/v6`, `github.com/modelcontextprotocol/go-sdk` and their dependencies. The Docker build collects the license texts of all Go modules and Rust crates into `/licenses/go-packages` and `/licenses/rust-packages`. Crates without a license file are listed in `WITHOUT-LICENSE-FILE.txt`, with their `Cargo.toml`, which names the license.

## Before publishing an image

All open items are in the [release checklist](docs/docker-release-checklist.md). For licenses:

- **Pandoc:** provide the complete source of the exact version together with the image, including the Haskell libraries that are linked into it. A link to the upstream repository is not enough.
- **Tectonic:** collect the notices of the libraries that are linked into its official build. The image only has Tectonic's own license.
- **LaTeX packages:** check the license of every package in the image. It only has the text of the LPPL.
