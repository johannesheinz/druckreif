# Before the Docker image becomes public

The image is built and tested locally. These items are open before anyone else can download it. Running your own [server](server.md) does not need them. Status: 2026-12-28.

## Must be done

- [ ] **Pandoc source (GPL).** Every release includes it, see `tools/pandoc_source.py`. The list of libraries comes from texts in the program, so one could be missing. Compare it once with a real build plan of Pandoc.
- [ ] **Missing license texts.** Collect the notices of the libraries inside the official Pandoc program, and check that Typst's `NOTICE` covers its libraries. See [third-party notices](../THIRD-PARTY-NOTICES.md).
- [ ] **Windows.** The Windows tests in GitHub Actions have never run. A release is only possible when they pass. Then try the ZIP once on a real Windows computer.
- [ ] **First release.** The release workflow has never run, because there is no GitHub project yet. Try it with a private project first. Signing is skipped there.
- [ ] **amd64 or arm64.** The release scans only the amd64 image. The contents are the same versions, but the arm64 one is not scanned.
- [ ] **Security contact.** `SECURITY.md` exists. Turn on "Private vulnerability reporting" in the settings of the GitHub project, or the described button is missing.

## Should be done

- [ ] **Regular scans.** GitHub Actions scans weekly. Decide who looks at a failed scan.
- [ ] **Updates.** Renovate proposes them. Create its [access token](development.md#updates), and decide who merges Pandoc and Typst, and how fast after a security fix.
- [ ] **Real amd64 machine.** amd64 is only tested under emulation.
- [ ] **Real Linux host.** Check file ownership and `--interactive` with `docker/druckreif` in a normal Linux terminal.

## Result of the last scan

`make scan` writes an SBOM (CycloneDX) and `vulnerabilities.txt` to `build/scan/`. Scanners: Syft 1.58.0, Grype 0.124.0 and OSV-Scanner 2.8.1. Result on 2026-12-29: 620 components, 26 findings, all in Typst.

- **druckreif, its libraries and the Go standard library:** no findings.
- **Pandoc:** no findings in the Haskell packages that could be recognized.
- **Typst:** 8 of the findings are in `zip`, which only the command line tool uses, for updating itself. 2 are in `tiny_http`, the web server for the live preview of `typst watch`. druckreif only runs `typst compile`. None was found that a document can reach. All need a new Typst release. They are listed in `tools/accepted_findings.txt`.

"Cannot be reached" comes from reading the dependency lists, not from testing an attack.

**Limits of the scan:** the packages of Typst come from its lock file, which also lists packages that are only used for building or testing. The versions of the C libraries in Pandoc and Typst are not known, so they are missing from the SBOM.
