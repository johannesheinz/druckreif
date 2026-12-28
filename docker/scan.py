"""Writes a list of contents (SBOM) for each image and scans it for known vulnerabilities.

python3 docker/scan.py [IMAGE...]

The tools are static programs, so a scanner alone misses most of what is in them. This script adds
the crates of Typst and Tectonic from their lock files, and the Haskell packages of Pandoc and the
C libraries of Tectonic from the version texts in the programs. Nothing about the images leaves
this computer: the vulnerability databases are downloaded, and the scan runs without network.
"""
import json
import os
import re
import subprocess
import sys
import tarfile
import tomllib
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docker" / "scan-output"
IMAGES = ["druckreif-golang", "druckreif-rust", "druckreif-golang-typst", "druckreif-rust-typst"]
SYFT = "anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03"
GRYPE = "anchore/grype:v0.124.0@sha256:4a04a5aa499cf7b31034a7a64adc098d642ab35b76535db878503dfacf8e9a77"
OSV = "ghcr.io/google/osv-scanner:v2.8.1@sha256:d643fe87a1690564aad3675d994a2b602b03ac8284f54ee832b2222d0c0c2612"
LOCK_FILES = {
    "usr/local/bin/typst": "https://raw.githubusercontent.com/typst/typst/v0.15.1/Cargo.lock",
    "usr/local/bin/tectonic": "https://raw.githubusercontent.com/tectonic-typesetting/tectonic/tectonic%400.17.0/Cargo.lock",
}
HASKELL_UNIT = re.compile(rb"([A-Za-z][A-Za-z0-9-]*?)-(\d+(?:\.\d+)+)-(?:inplace|[0-9a-f]{4,64})")
C_LIBRARIES = {
    "libpng": rb"libpng version (\d+\.\d+\.\d+)",
    "zlib": rb"inflate (\d+\.\d+(?:\.\d+)+) Copyright",
    "libexpat": rb"expat_(\d+\.\d+\.\d+)",
}
VENDORS = {"libpng": "libpng", "zlib": "zlib", "libexpat": "libexpat_project"}


def scanner(image, *args, network="none", **variables):
    options = [option for name, value in variables.items() for option in ("--env", f"{name}={value}")]
    command = ["docker", "run", "--rm", "--network", network, "--cap-drop", "ALL", "--user", f"{os.getuid()}:{os.getgid()}",
               "--tmpfs", "/tmp:mode=1777", "--volume", f"{OUTPUT}:/scan", "--env", "HOME=/tmp", *options, image, *args]
    return subprocess.run(command, stdout=subprocess.PIPE, encoding="utf-8")


def component(kind, name, version, origin, **more):
    purl = f"pkg:{kind}/{name}@{version}"
    return {"type": "library", "bom-ref": f"{purl}#{origin}", "name": name, "version": version, "purl": purl,
            "properties": [{"name": "found-in", "value": origin}], **more}


def hidden_components(archive):
    names = {member.name for member in archive}
    for program, url in LOCK_FILES.items():
        if program in names:
            with urllib.request.urlopen(url, timeout=60) as response:
                lock = tomllib.loads(response.read().decode())
            for package in lock["package"]:
                if "source" in package:
                    yield component("cargo", package["name"], package["version"], f"{program} (lock file)")
    if "licenses/rust-packages/PACKAGES.txt" in names:
        for line in archive.extractfile("licenses/rust-packages/PACKAGES.txt").read().decode().splitlines():
            name, version, *_ = line.split()
            yield component("cargo", name, version.removeprefix("v"), "opt/druckreif/druckreif")
    pandoc = archive.extractfile("usr/local/bin/pandoc").read()
    for name, version in sorted({(name.decode(), version.decode()) for name, version in HASKELL_UNIT.findall(pandoc)}):
        yield component("hackage", name, version, "usr/local/bin/pandoc")
    if "usr/local/bin/tectonic" in names:
        tectonic = archive.extractfile("usr/local/bin/tectonic").read()
        for name, pattern in C_LIBRARIES.items():
            if not (match := re.search(pattern, tectonic)):
                sys.exit(f"cannot find the version of {name} in Tectonic")
            version = match[1].decode()
            cpe = f"cpe:2.3:a:{VENDORS[name]}:{name}:{version}:*:*:*:*:*:*:*"
            yield component("generic", name, version, "usr/local/bin/tectonic", cpe=cpe)


def export(image, target):
    container = subprocess.run(["docker", "create", "--pull=never", image], check=True, capture_output=True, text=True).stdout.strip()
    try:
        subprocess.run(["docker", "export", "--output", target, container], check=True)
    finally:
        subprocess.run(["docker", "rm", container], check=True, capture_output=True)


def write_sbom(image):
    folder = OUTPUT / image
    folder.mkdir(parents=True, exist_ok=True)
    files, saved = folder / "files.tar", folder / "image.tar"
    export(image, files)
    subprocess.run(["docker", "save", "--output", saved, f"{image}:latest"], check=True)
    result = scanner(SYFT, "scan", f"docker-archive:/scan/{image}/image.tar", "--output", "cyclonedx-json", SYFT_CHECK_FOR_APP_UPDATE="false")
    result.check_returncode()
    sbom = json.loads(result.stdout)
    for entry in sbom.get("components", []):
        # OSV-Scanner cannot compare "go1.27.5" and would report every old bug of Go.
        if entry["name"] == "stdlib":
            for field in ("version", "purl"):
                entry[field] = entry[field].replace("go1.", "1.")
    with tarfile.open(files) as archive:
        sbom.setdefault("components", []).extend(hidden_components(archive))
    files.unlink()
    saved.unlink()
    path = folder / "sbom.cdx.json"
    path.write_text(json.dumps(sbom, indent=1) + "\n", encoding="utf-8")
    return path, sbom


def grype_findings(sbom_path):
    report = scanner(GRYPE, f"sbom:{sbom_path}", "--output", "json", GRYPE_DB_CACHE_DIR="/scan/grype-db", GRYPE_DB_AUTO_UPDATE="false",
                     GRYPE_CHECK_FOR_APP_UPDATE="false")
    report.check_returncode()
    for match in json.loads(report.stdout)["matches"]:
        vulnerability, artifact = match["vulnerability"], match["artifact"]
        names = {vulnerability["id"], *(related["id"] for related in match["relatedVulnerabilities"])}
        yield artifact["name"], artifact["version"], names, vulnerability["severity"], ", ".join(vulnerability["fix"]["versions"])


def osv_findings(sbom_path):
    # The databases are downloaded whole, so no package names are sent.
    report = scanner(OSV, "scan", "source", "--offline-vulnerabilities", "--download-offline-databases", "--format", "json",
                     "--lockfile", sbom_path, network="bridge", OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY="/scan/osv-db")
    if report.returncode not in (0, 1):  # 1 means that something was found
        report.check_returncode()
    for result in json.loads(report.stdout)["results"]:
        for entry in result["packages"]:
            for vulnerability in entry["vulnerabilities"]:
                fixed = {event["fixed"] for affected in vulnerability["affected"] for scope in affected.get("ranges", [])
                         for event in scope["events"] if "fixed" in event}
                severity = vulnerability.get("database_specific", {}).get("severity", "unrated").capitalize()
                names = {vulnerability["id"], *vulnerability.get("aliases", [])}
                yield entry["package"]["name"], entry["package"]["version"], names, severity, ", ".join(sorted(fixed))


def merge(findings):
    merged = []
    for name, version, names, severity, fixed in findings:
        for known in merged:
            if known["package"] == f"{name} {version}" and known["names"] & names:
                known["names"] |= names
                break
        else:
            merged.append({"package": f"{name} {version}", "names": names, "severity": severity, "fixed": fixed})
    return sorted(merged, key=lambda finding: (finding["package"], sorted(finding["names"])))


def main():
    OUTPUT.mkdir(exist_ok=True)
    scanner(GRYPE, "db", "update", network="bridge", GRYPE_DB_CACHE_DIR="/scan/grype-db").check_returncode()
    for image in sys.argv[1:] or IMAGES:
        path, sbom = write_sbom(image)
        origins = {}
        for entry in sbom["components"]:
            origin = next((p["value"] for p in entry.get("properties", []) if p["name"] == "found-in"), "opt/druckreif/druckreif")
            origins.setdefault(f"{entry['name']} {entry.get('version')}", set()).add(PurePosixPath(origin.split()[0]).name)
        inside = f"/scan/{path.relative_to(OUTPUT)}"
        findings = merge([*grype_findings(inside), *osv_findings(inside)])
        lines = [f"{f['severity']:<10} {f['package']:<24} {'+'.join(sorted(origins[f['package']])):<18} {' '.join(sorted(f['names']))}"
                 f" (fixed in: {f['fixed'] or 'unknown'})" for f in findings]
        (path.parent / "vulnerabilities.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n== {image}: {len(sbom['components'])} components, {len(findings)} findings, see {path.parent.relative_to(ROOT)}")
        print(*lines, sep="\n", flush=True)


if __name__ == "__main__":
    main()
