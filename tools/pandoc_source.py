"""Collects the source of Pandoc and its libraries, which the GPL requires next to a published image.

python3 tools/pandoc_source.py    # writes build/release/pandoc-VERSION-source.tar
"""
import io
import sys
import tarfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from libraries import libraries, version_of

ROOT = Path(__file__).resolve().parent.parent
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
    packages = libraries("Pandoc")
    pandoc = version_of("Pandoc")
    compiler = next(version for name, version in packages if name == "ghc")
    files = {
        f"pandoc-{pandoc}.tar.gz": download(f"https://github.com/jgm/pandoc/archive/refs/tags/{pandoc}.tar.gz"),
        # Also has the source of GMP and of the libraries that belong to the compiler.
        f"ghc-{compiler}-src.tar.xz": download(f"https://downloads.haskell.org/ghc/{compiler}/ghc-{compiler}-src.tar.xz"),
    }
    with ThreadPoolExecutor(4) as pool:
        sources = dict(pool.map(library, [f"{name}-{version}" for name, version in packages if name not in ("ghc", "pandoc")]))
    with tarfile.open(fileobj=io.BytesIO(files[f"ghc-{compiler}-src.tar.xz"])) as source:
        names = source.getnames()
    if not any("gmp" in name and ".tar" in name for name in names):
        sys.exit("the source of the compiler does not contain GMP")
    in_compiler = {name.split("/")[2] for name in names if name.count("/") >= 2 and name.split("/")[1] == "libraries"}
    for package, data in sources.items():
        if data:
            files[f"libraries/{package}.tar.gz"] = data
        elif package.rsplit("-", 1)[0] not in {*in_compiler, "rts"}:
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
