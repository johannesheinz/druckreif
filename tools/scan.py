"""Writes a list of contents (SBOM) of Docker images and scans them for known vulnerabilities.

python3 tools/scan.py IMAGE:TAG...    # writes build/scan/sbom-TAG.cdx.json and vulnerabilities.txt

The programs are static, so a scanner alone misses most of what is in them. This script adds the
libraries of Typst and Pandoc from docker/licenses/.
It fails if there are findings that are not in tools/accepted_findings.txt.
Nothing about the image leaves this computer: the vulnerability databases are downloaded, and the
scan runs without network.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from libraries import libraries

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "build" / "scan"
SYFT = "anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03"
GRYPE = "anchore/grype:v0.124.0@sha256:4a04a5aa499cf7b31034a7a64adc098d642ab35b76535db878503dfacf8e9a77"
OSV = "ghcr.io/google/osv-scanner:v2.8.1@sha256:d643fe87a1690564aad3675d994a2b602b03ac8284f54ee832b2222d0c0c2612"
ACCEPTED = ROOT / "tools" / "accepted_findings.txt"


def scanner(image, *args, network="none", **variables):
    options = [option for name, value in variables.items() for option in ("--env", f"{name}={value}")]
    command = ["docker", "run", "--rm", "--network", network, "--cap-drop", "ALL", "--user", f"{os.getuid()}:{os.getgid()}",
               "--tmpfs", "/tmp:mode=1777", "--volume", f"{OUTPUT}:/scan", "--env", "HOME=/tmp", *options, image, *args]
    return subprocess.run(command, stdout=subprocess.PIPE, encoding="utf-8")


def hidden_components():
    for tool, kind in (("Typst", "cargo"), ("Pandoc", "hackage")):
        for name, version in libraries(tool):
            purl = f"pkg:{kind}/{name}@{version}"
            yield {"type": "library", "bom-ref": f"{purl}#{tool}", "name": name, "version": version, "purl": purl,
                   "properties": [{"name": "found-in", "value": tool.lower()}]}


def write_sbom(image):
    saved = OUTPUT / "image.tar"
    subprocess.run(["docker", "save", "--output", saved, image], check=True)
    result = scanner(SYFT, "scan", "docker-archive:/scan/image.tar", "--output", "cyclonedx-json", SYFT_CHECK_FOR_APP_UPDATE="false")
    result.check_returncode()
    sbom = json.loads(result.stdout)
    for entry in sbom.get("components", []):
        # OSV-Scanner cannot compare "go1.27.5" and would report every old bug of Go.
        if entry["name"] == "stdlib":
            for field in ("version", "purl"):
                entry[field] = entry[field].replace("go1.", "1.")
    sbom.setdefault("components", []).extend(hidden_components())
    saved.unlink()
    path = OUTPUT / f"sbom-{image.rpartition(':')[2]}.cdx.json"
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
    if len(sys.argv) < 2 or not all(":" in image for image in sys.argv[1:]):
        sys.exit(__doc__)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    scanner(GRYPE, "db", "update", network="bridge", GRYPE_DB_CACHE_DIR="/scan/grype-db").check_returncode()
    origins, found = {}, []
    for image in sys.argv[1:]:
        path, sbom = write_sbom(image)
        for entry in sbom["components"]:
            origin = next((p["value"] for p in entry.get("properties", []) if p["name"] == "found-in"), "druckreif")
            origins.setdefault(f"{entry['name']} {entry.get('version')}", set()).add(origin)
        print(f"{image}: {len(sbom['components'])} components", flush=True)
        inside = f"/scan/{path.name}"
        found += [*grype_findings(inside), *osv_findings(inside)]
    findings = merge(found)
    lines = [f"{f['severity']:<10} {f['package']:<24} {'+'.join(sorted(origins[f['package']])):<18} {' '.join(sorted(f['names']))}"
             f" (fixed in: {f['fixed'] or 'unknown'})" for f in findings]
    (OUTPUT / "vulnerabilities.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n== {len(findings)} findings, see {OUTPUT.relative_to(ROOT)}")
    print(*lines, sep="\n", flush=True)
    accepted = {line.split()[0] for line in ACCEPTED.read_text(encoding="utf-8").splitlines() if not line.startswith("#")}
    new = [line for line, finding in zip(lines, findings) if not finding["names"] & accepted]
    if new:
        sys.exit("\n".join([f"\n{len(new)} new findings, not in tools/accepted_findings.txt:", *new]))


if __name__ == "__main__":
    main()
