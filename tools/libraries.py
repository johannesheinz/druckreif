"""Lists the libraries inside the official Pandoc and Typst programs, with their license texts.

python3 tools/libraries.py    # writes docker/licenses/*-libraries.txt, needs Docker

Run it after an update of Pandoc or Typst. The programs do not name all of their libraries. So the list
of Typst is its lock file, and the list of Pandoc is the build plan for the day of its release.
"""
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "docker" / "tools.json"
HASKELL_UNIT = re.compile(rb"([A-Za-z][A-Za-z0-9-]*?)-(\d+(?:\.\d+)+)-(?:inplace|[0-9a-f]{4,64})")
LICENSE_FILE = re.compile(r"licen[sc]e|copying|copyright|notice|patents|authors", re.IGNORECASE)
CODE = {".hs", ".rs", ".go", ".pm", ".py", ".c", ".h"}
DECLARED = re.compile(r'(?im)^license\s*[:=]\s*"?([^"\n]+?)"?\s*$')
# The same options as "debpkg" in the Makefile of Pandoc.
PANDOC_OPTIONS = "-f-export-dynamic -fembed_data_files -fserver -flua --enable-executable-static"
# Both programs are static, so they also contain the standard library of their language and of C.
ALSO_INSIDE = {
    "Pandoc": {"musl, the C library": "https://raw.githubusercontent.com/emscripten-core/emscripten/4.0.0/system/lib/libc/musl/COPYRIGHT"},
    "Typst": {"musl, the C library": "https://raw.githubusercontent.com/emscripten-core/emscripten/4.0.0/system/lib/libc/musl/COPYRIGHT",
              "the standard library of Rust": "https://raw.githubusercontent.com/rust-lang/rust/1.95.0/LICENSE-MIT"},
}
PACKAGE = {
    "Pandoc": "https://hackage.haskell.org/package/{0}-{1}/{0}-{1}.tar.gz",
    "Typst": "https://static.crates.io/crates/{0}/{0}-{1}.crate",
}


def version_of(tool):
    return next(entry["version"] for entry in json.loads(TOOLS.read_text(encoding="utf-8")) if entry["name"] == tool)


def list_path(tool):
    return ROOT / "docker" / "licenses" / f"{tool.lower()}-libraries.txt"


def libraries(tool):
    """Reads the name and version of every library from the finished list."""
    title, entries = list_path(tool).read_text(encoding="utf-8").split("\n\n")[:2]
    if not title.startswith(f"Libraries in {tool} {version_of(tool)} "):
        sys.exit(f"{list_path(tool).relative_to(ROOT)} belongs to another version, run: make licenses")
    return [tuple(line.split(" ")[:2]) for line in entries.splitlines()]


def download(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "license-collector"}), timeout=120) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            error.add_note(url)
            raise
        except OSError:
            if attempt == 3:
                raise


def typst_libraries(version):
    lock = tomllib.loads(download(f"https://raw.githubusercontent.com/typst/typst/v{version}/Cargo.lock").decode())
    # Packages from git are only used for the tests of Typst.
    return {(package["name"], package["version"]) for package in lock["package"] if package.get("source", "").startswith("registry+")}


def named_in_program():
    found = set()
    for architecture in ("amd64", "arm64"):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, ROOT / "docker" / "fetch_tools.py", architecture, folder], check=True)
            program = (Path(folder) / "bin" / "pandoc").read_bytes()
        found |= {(name.decode(), version.decode()) for name, version in HASKELL_UNIT.findall(program)}
    return found


def linked(plan):
    units = {unit["id"]: unit for unit in plan["install-plan"]}
    waiting = [name for name, unit in units.items() if unit["pkg-name"] == "pandoc-cli" and unit.get("component-name") == "exe:pandoc"]
    seen = set()
    while waiting:
        if (name := waiting.pop()) not in seen:
            seen.add(name)
            parts = units[name].get("components", {"lib": units[name]})
            waiting += [dependency for part, content in parts.items() if part != "setup" for dependency in content["depends"]]
    return {(units[name]["pkg-name"], units[name]["pkg-version"]) for name in seen}


def pandoc_libraries(version):
    named = named_in_program()
    compiler = next(number for name, number in named if name == "ghc")
    day = json.loads(download(f"https://api.github.com/repos/jgm/pandoc/releases/tags/{version}"))["published_at"]
    script = f"""mkdir /pandoc && cd /pandoc && tar -xz --strip-components=1 && cabal update "hackage.haskell.org,{day}" >&2 &&
        cabal build --dry-run {PANDOC_OPTIONS} --index-state={day} pandoc-cli >&2 && cat dist-newstyle/cache/plan.json"""
    plan = subprocess.run(["docker", "run", "--rm", "--interactive", f"haskell:{compiler}-slim-bookworm", "sh", "-c", script], check=True,
                          input=download(f"https://github.com/jgm/pandoc/archive/refs/tags/{version}.tar.gz"), stdout=subprocess.PIPE).stdout
    found = linked(json.loads(plan)) | {("ghc", compiler)}
    if missing := named - found:
        sys.exit(f"the build plan differs from the program, which contains {sorted(missing)}")
    return found


def license_of(tool, library):
    """Returns the declared license, and the license texts in the package."""
    try:
        package = download(PACKAGE[tool].format(*library))
    except urllib.error.HTTPError as error:
        if error.code != 404 or tool != "Pandoc":
            raise
        return "part of ghc", []
    texts, declared = [], None
    with tarfile.open(fileobj=io.BytesIO(package)) as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if not member.isfile():
                continue
            if LICENSE_FILE.search(path.name) and path.suffix not in CODE:
                texts.append(archive.extractfile(member).read().decode("utf-8", "replace"))
            elif len(path.parts) == 2 and (path.suffix == ".cabal" or path.name == "Cargo.toml"):
                declared = DECLARED.search(archive.extractfile(member).read().decode("utf-8", "replace"))
    return declared.group(1) if declared else "see its text", texts


def normalized(text):
    return "\n".join(line.rstrip() for line in text.replace("\f", "").splitlines()).strip("\n")


def write_list(tool, found):
    found = sorted(found)
    with ThreadPoolExecutor(8) as pool:
        licenses = dict(zip(found, pool.map(lambda library: license_of(tool, library), found)))
    blocks = {}
    for (name, version), (_, texts) in licenses.items():
        for text in texts:
            users = blocks.setdefault(normalized(text), [])
            if f"{name} {version}" not in users:
                users.append(f"{name} {version}")
    for name, url in ALSO_INSIDE[tool].items():
        blocks.setdefault(normalized(download(url).decode()), []).append(name)
    without = [f"{name} {version}" for (name, version), (declared, texts) in licenses.items() if not texts and declared != "part of ghc"]
    parts = [f"Libraries in {tool} {version_of(tool)} with their licenses, and then the license texts. Written by tools/libraries.py.",
             "\n".join(f"{name} {version} {declared}" for (name, version), (declared, _) in licenses.items())]
    if without:
        parts.append(f"These packages contain no license text, only the name of the license above: {', '.join(without)}")
    parts += ["=" * 80 + f"\nLicense text of: {', '.join(users)}\n" + "-" * 80 + f"\n{text}" for text, users in blocks.items()]
    path = list_path(tool)
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {len(found)} libraries, {len(without)} without a text, {path.stat().st_size >> 10} KB")


if __name__ == "__main__":
    write_list("Typst", typst_libraries(version_of("Typst")))
    write_list("Pandoc", pandoc_libraries(version_of("Pandoc")))
