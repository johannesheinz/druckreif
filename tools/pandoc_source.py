"""Collects the source of Pandoc and its libraries, which the GPL requires next to a published image.

python3 tools/pandoc_source.py    # needs the SBOM from "make scan", writes build/release/pandoc-VERSION-source.tar
"""
import io
import json
import sys
import tarfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SBOM = ROOT / "build" / "scan" / "sbom.cdx.json"
OUTPUT = ROOT / "build" / "release"


def download(url):
    with urllib.request.urlopen(url, timeout=300) as response:
        return response.read()


def library(package):
    try:
        return package, download(f"https://hackage.haskell.org/package/{package}/{package}.tar.gz")
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        return package, None


def main():
    components = json.loads(SBOM.read_text(encoding="utf-8"))["components"]
    packages = {f"{c['name']}-{c['version']}" for c in components if c.get("purl", "").startswith("pkg:hackage/")}
    pandoc = next(p.removeprefix("pandoc-") for p in packages if p.removeprefix("pandoc-")[0].isdigit())
    compiler = next(p.removeprefix("ghc-") for p in packages if p.removeprefix("ghc-")[0].isdigit())
    files = {
        f"pandoc-{pandoc}.tar.gz": download(f"https://github.com/jgm/pandoc/archive/refs/tags/{pandoc}.tar.gz"),
        # Also has the source of GMP and of the libraries that belong to the compiler.
        f"ghc-{compiler}-src.tar.xz": download(f"https://downloads.haskell.org/ghc/{compiler}/ghc-{compiler}-src.tar.xz"),
    }
    with ThreadPoolExecutor(4) as pool:
        libraries = dict(pool.map(library, sorted(packages - {f"ghc-{compiler}", f"pandoc-{pandoc}"})))
    with tarfile.open(fileobj=io.BytesIO(files[f"ghc-{compiler}-src.tar.xz"])) as source:
        names = source.getnames()
    if not any("gmp" in name and ".tar" in name for name in names):
        sys.exit("the source of the compiler does not contain GMP")
    in_compiler = {name.split("/")[2] for name in names if name.count("/") >= 2 and name.split("/")[1] == "libraries"}
    for package, data in libraries.items():
        if data:
            files[f"libraries/{package}.tar.gz"] = data
        elif package.rsplit("-", 1)[0] not in in_compiler:
            sys.exit(f"no source found for {package}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / f"pandoc-{pandoc}-source.tar"
    with tarfile.open(target, "w") as archive:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(f"pandoc-{pandoc}-source/{name}")
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    print(f"{target.relative_to(ROOT)}: {len(files)} archives, {target.stat().st_size >> 20} MB")


if __name__ == "__main__":
    main()
