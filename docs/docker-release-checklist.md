# Release checklist

What is open before the first release, and what is known about the Docker image. Status: 2026-12-30.

## Must be done

- [ ] **Rehearsal.** Start the workflow "Release" by hand on `main`, see [Publish a release](development.md#publish-a-release).

## Should be done

- [ ] **Real Windows computer.** Try the ZIP once. The release workflow renders a document with it, but only on a server of GitHub.
- [ ] **`--interactive` in Docker.** Try it once with `docker/druckreif` in a normal Linux terminal.

## Result of the last scan

`make scan` writes a list of contents (SBOM, CycloneDX) for each image and `vulnerabilities.txt` to `build/scan/`. Scanners: Syft 1.58.0, Grype 0.124.0 and OSV-Scanner 2.8.1. Result on 2026-12-30, the same for amd64 and arm64: 661 components, 27 findings, 26 in Typst and 1 in Pandoc.

- **druckreif, its libraries and the Go standard library:** no findings.
- **Pandoc:** `HSEC-2023-0007` in `base`, the standard library of Haskell. One of its functions needs endless time and memory for numbers such as `1e999999999`. No version of `base` fixes it. Documents with such numbers in the header, text, tables, formulas, code and image sizes did not trigger it, and time and memory are limited anyway.
- **Typst:** 8 of the findings are in `zip`, which only the command line tool uses, for updating itself. 2 are in `tiny_http`, the web server for the live preview of `typst watch`. druckreif only runs `typst compile`. None was found that a document can reach. All need a new Typst release.

All of them are listed in `tools/accepted_findings.txt`. For Typst, "cannot be reached" comes from reading the dependency lists, not from testing an attack.

**Limits of the scan:** the packages of Typst come from its lock file, which also lists packages that are only used for building or testing. The versions of the C libraries in Pandoc and Typst are not known, so they are missing from the SBOM.
