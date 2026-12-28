# Before the Docker image becomes public

The image is built and tested locally. These items are open before anyone else can download it. Running your own [server](server.md) does not need them. Status: 2026-12-28.

## Must be done

- [ ] **Pandoc source (GPL).** Publish the complete source of Pandoc 3.15 next to the image, including its Haskell libraries. A link is not enough.
- [ ] **Missing license texts.** Collect the notices of the libraries inside the official Pandoc program, and check that Typst's `NOTICE` covers its libraries. See [third-party notices](../THIRD-PARTY-NOTICES.md).
- [ ] **Publishing itself.** Choose a registry, and publish from a clean automated build, not from a laptop. Use version tags, not only `latest`, and one tag for arm64 and amd64 together.
- [ ] **SBOM and signature.** Attach the SBOM and sign the image, so that users can check where it comes from. `make scan` writes the SBOM, but nothing is attached or signed yet, and only the image for this computer's processor is scanned.
- [ ] **Security contact.** `SECURITY.md` exists. Turn on "Private vulnerability reporting" in the settings of the GitHub project, or the described button is missing.

## Should be done

- [ ] **Regular scans.** GitHub Actions scans weekly. Decide who looks at a failed scan.
- [ ] **Updates.** Dependabot proposes most of them. Decide who updates Pandoc and Typst, and how fast after a security fix.
- [ ] **Real amd64 machine.** amd64 is only tested under emulation.
- [ ] **Real Linux host.** Check file ownership and `--interactive` with `docker/druckreif` in a normal Linux terminal.

## Result of the last scan

`make scan` writes an SBOM (CycloneDX) and `vulnerabilities.txt` to `build/scan/`. Scanners: Syft 1.58.0, Grype 0.124.0 and OSV-Scanner 2.8.1. Result: 620 components, 24 findings, all in Typst.

- **druckreif, its libraries and the Go standard library:** no findings.
- **Pandoc:** no findings in the Haskell packages that could be recognized.
- **Typst:** 8 of the findings are in `zip`, which only the command line tool uses, for updating itself. None was found that a document can reach. All need a new Typst release. They are listed in `tools/accepted_findings.txt`.

"Cannot be reached" comes from reading the dependency lists, not from testing an attack.

**Limits of the scan:** the packages of Typst come from its lock file, which also lists packages that are only used for building or testing. The versions of the C libraries in Pandoc and Typst are not known, so they are missing from the SBOM.
