"""Packs the program for macOS, Linux and Windows into build/release: python3 tools/build_release.py 1.0.0

Each archive has everything except Pandoc and Typst. The fonts have to be downloaded before.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "build" / "release"
PLATFORMS = [("darwin", "arm64"), ("darwin", "amd64"), ("linux", "arm64"), ("linux", "amd64"), ("windows", "amd64")]
INCLUDED = ["assets", "licenses", "docs", "README.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE", "THIRD-PARTY-NOTICES.md"]


def reproducible(entry):
    entry.uid = entry.gid = entry.mtime = 0
    entry.uname = entry.gname = ""
    return None if Path(entry.name).name == ".DS_Store" else entry


def write_tar(path, contents):
    with tarfile.open(path, "w:gz") as archive:
        for name, source in contents.items():
            archive.add(source, name, filter=reproducible)


def write_zip(path, contents):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, source in contents.items():
            for file in sorted(source.rglob("*")) if source.is_dir() else [source]:
                if file.is_file() and file.name != ".DS_Store":
                    entry = zipfile.ZipInfo(f"{name}/{file.relative_to(source).as_posix()}" if source.is_dir() else name)
                    archive.writestr(entry, file.read_bytes(), zipfile.ZIP_DEFLATED)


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
        name = "druckreif.exe" if system == "windows" else "druckreif"
        contents = {f"{folder}/{name}": program, f"{folder}/licenses/go-packages": libraries}
        contents |= {f"{folder}/{name}": ROOT / name for name in INCLUDED}
        if system == "windows":
            write_zip(OUTPUT / f"{folder}.zip", contents)
        else:
            write_tar(OUTPUT / f"{folder}.tar.gz", contents)
        program.unlink()
        print(folder, flush=True)
    shutil.rmtree(libraries)


if __name__ == "__main__":
    main()
