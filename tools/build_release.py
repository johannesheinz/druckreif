"""Packs the program for macOS and Linux into build/release: python3 tools/build_release.py 1.0.0

Each archive has everything except Pandoc and Typst. The fonts have to be downloaded before.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "build" / "release"
PLATFORMS = [("darwin", "arm64"), ("darwin", "amd64"), ("linux", "arm64"), ("linux", "amd64")]
INCLUDED = ["assets", "licenses", "docs", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md"]


def reproducible(entry):
    entry.uid = entry.gid = entry.mtime = 0
    entry.uname = entry.gname = ""
    return None if Path(entry.name).name == ".DS_Store" else entry


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit("give the version, such as 1.0.0")
    version = sys.argv[1]
    if not (ROOT / "assets" / "fonts").is_dir():
        sys.exit("the fonts are missing, run python3 tools/fetch_fonts.py")
    shutil.rmtree(OUTPUT, ignore_errors=True)
    OUTPUT.mkdir(parents=True)
    libraries = OUTPUT / "go-packages"
    subprocess.run(["sh", "docker/collect_licenses.sh", libraries], cwd=ROOT, check=True)
    for system, architecture in PLATFORMS:
        program = OUTPUT / "druckreif"
        subprocess.run(["go", "build", "-trimpath", "-ldflags", f"-s -w -X main.version={version}", "-o", program, "./cmd/druckreif"],
                       cwd=ROOT, check=True, env=os.environ | {"CGO_ENABLED": "0", "GOOS": system, "GOARCH": architecture})
        folder = f"druckreif-{version}-{'macos' if system == 'darwin' else system}-{architecture}"
        with tarfile.open(OUTPUT / f"{folder}.tar.gz", "w:gz") as archive:
            archive.add(program, f"{folder}/druckreif", filter=reproducible)
            archive.add(libraries, f"{folder}/licenses/go-packages", filter=reproducible)
            for name in INCLUDED:
                archive.add(ROOT / name, f"{folder}/{name}", filter=reproducible)
        program.unlink()
        print(f"{folder}.tar.gz", flush=True)
    shutil.rmtree(libraries)


if __name__ == "__main__":
    main()
