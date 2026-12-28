# Before the Docker images become public

The images are built and tested locally. These items are open before anyone else can download them. Status: 2026-12-28.

## Must be done

- [ ] **Old image library in Tectonic.** Tectonic 0.17.0, the latest release, contains libpng 1.6.37 from 2019 with 11 known vulnerabilities, 8 of them rated high. LaTeX rendering reads PNG files from the document with it, so a prepared image could attack the program. Options:
  - publish only the two Typst images for now (recommended),
  - build Tectonic ourselves with current libraries,
  - report it upstream and wait for a release.
- [ ] **Pandoc source (GPL).** Publish the complete source of Pandoc 3.15 next to the images, including its Haskell libraries. A link is not enough.
- [ ] **Missing license texts.** Collect the notices of the libraries inside the official Pandoc and Tectonic programs, and check the license of every LaTeX package. See [third-party notices](../THIRD-PARTY-NOTICES.md).
- [ ] **Publishing itself.** Choose a registry, and publish from a clean automated build, not from a laptop. Use version tags, not only `latest`, and one tag for arm64 and amd64 together.
- [ ] **SBOM and signature.** Attach the SBOM of each image and sign the images, so that users can check where they come from. `docker/scan.py` writes the SBOMs, but nothing is attached or signed yet, and only the images for this computer's processor are scanned.
- [ ] **Security contact.** Add a `SECURITY.md` that says how to report a vulnerability.

## Should be done

- [ ] **Regular scans.** Run `docker/scan.py` before every release and weekly after it, because new vulnerabilities appear in unchanged images.
- [ ] **Updates.** Decide who updates the pinned tools and base images, and how fast after a security fix.
- [ ] **Real amd64 machine.** amd64 is only tested under emulation.
- [ ] **Real Linux host.** Check file ownership and `--interactive` with `docker/druckreif` in a normal Linux terminal.
- [ ] **Rust version.** Drop the extra toolchain download from the Dockerfile when the official Rust image has 1.101.

## Result of the first scan

`python3 docker/scan.py` writes an SBOM (CycloneDX) and `vulnerabilities.txt` for each image to `docker/scan-output/`. Scanners: Syft 1.58.0, Grype 0.124.0 and OSV-Scanner 2.8.1.

| Image | Components | Findings |
|---|--:|--:|
| `druckreif-golang` | 1051 | 132 |
| `druckreif-rust` | 1126 | 132 |
| `druckreif-golang-typst` | 611 | 24 |
| `druckreif-rust-typst` | 686 | 24 |

- **Our own programs:** no findings in the Go and Rust versions, their libraries or the Go standard library.
- **Pandoc:** no findings in the Haskell packages that could be recognized.
- **Typst:** 24 findings, 8 of them in `zip`, which only the command line tool uses, for updating itself. None was found that a document can reach. All need a new Typst release.
- **Tectonic:** 108 findings. libpng is the serious one. Most others are in code for downloads and for watching files, which rendering without network does not use, and in the XML parser `libexpat`, which only reads font settings that the images do not have.

"Cannot be reached" comes from reading the dependency lists, not from testing an attack.

**Limits of the scan:** the crates of Typst and Tectonic come from their lock files, which also list packages that are only used for building or testing. The versions of FreeType, HarfBuzz, ICU, Graphite and Fontconfig in Tectonic and of the C libraries in Pandoc and Typst are not known, so they are missing from the SBOM.
