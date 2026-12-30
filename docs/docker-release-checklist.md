# Release checklist

What is open before the first release, and what is known about the Docker image. Status: 2026-12-30.

## Must be done

- [ ] **Pandoc source (GPL).** Every release includes it, see `tools/pandoc_source.py`. The list of libraries comes from texts in the program, so one could be missing. Compare it once with a real build plan of Pandoc.
- [ ] **Missing license texts.** Collect the notices of the libraries inside the official Pandoc program, and check that Typst's `NOTICE` covers its libraries. See [third-party notices](../THIRD-PARTY-NOTICES.md).
- [ ] **Scan for arm64.** The release scans only the amd64 image. The contents are the same versions, but the arm64 one is not scanned.
- [ ] **Rehearsal.** The release workflow has never run. Try everything except publishing first.

## Should be done

- [ ] **Real Windows computer.** Try the ZIP once. GitHub Actions runs the Windows tests, but not with the packed ZIP.
- [ ] **`--interactive` in Docker.** Try it once with `docker/druckreif` in a normal Linux terminal.

## Result of the last scan

`make scan` writes an SBOM (CycloneDX) and `vulnerabilities.txt` to `build/scan/`. Scanners: Syft 1.58.0, Grype 0.124.0 and OSV-Scanner 2.8.1. Result on 2026-12-29: 620 components, 26 findings, all in Typst.

- **druckreif, its libraries and the Go standard library:** no findings.
- **Pandoc:** no findings in the Haskell packages that could be recognized.
- **Typst:** 8 of the findings are in `zip`, which only the command line tool uses, for updating itself. 2 are in `tiny_http`, the web server for the live preview of `typst watch`. druckreif only runs `typst compile`. None was found that a document can reach. All need a new Typst release. They are listed in `tools/accepted_findings.txt`.

"Cannot be reached" comes from reading the dependency lists, not from testing an attack.

**Limits of the scan:** the packages of Typst come from its lock file, which also lists packages that are only used for building or testing. The versions of the C libraries in Pandoc and Typst are not known, so they are missing from the SBOM.
