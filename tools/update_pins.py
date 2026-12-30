"""Completes an update after the version of a font or program was changed in its JSON file. Renovate runs this.

python3 tools/update_pins.py "Typst"    # new checksums, and the new version in the program and the guides
python3 tools/update_pins.py "OSV Scanner"    # new checksum of its image in tools/scan.py
python3 tools/update_pins.py --check    # only checks that the same versions are named everywhere
"""
import hashlib
import io
import json
import re
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from libraries import libraries

ROOT = Path(__file__).resolve().parent.parent
PIN_FILES = ["assets/fonts.json", "docker/tools.json", "tests/tools.json"]
NOTICES = "THIRD-PARTY-NOTICES.md"
GUIDES = ["README.md", NOTICES, "docs/command-line.md", "docs/development.md"]
PROGRAM = "cmd/druckreif/tools.go"
SCAN = "tools/scan.py"
OSV_IMAGE = re.compile(r'(?<="ghcr\.io/)(google/osv-scanner):(v[\d.]+)@sha256:[0-9a-f]{64}')
MULTI_PLATFORM_IMAGE = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def download(url, **headers):
    print("downloading", url, flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=300) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"{url} answers with status {error.code}. Compare the address with the files of the release.")


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def names_in(archive):
    if zipfile.is_zipfile(io.BytesIO(archive)):
        with zipfile.ZipFile(io.BytesIO(archive)) as content:
            return {PurePosixPath(name).name for name in content.namelist()}
    with tarfile.open(fileobj=io.BytesIO(archive)) as content:
        return {PurePosixPath(member.name).name for member in content if member.isfile()}


def update_program(tool):
    for archive in tool["archives"].values():
        data = download(archive["url"].format(version=tool["version"]))
        names = names_in(data)
        if missing := [name for name in tool["members"] if name not in names and f"{name}.exe" not in names]:
            sys.exit(f"{archive['url']} does not contain {', '.join(missing)}")
        archive["sha256"] = checksum(data)
    for file in tool["files"]:
        file["sha256"] = checksum(download(file["url"].format(version=tool["version"])))


def update_font(source):
    version = source["version"]
    if "archive" not in source:
        for font in source["files"]:
            font["sha256"] = checksum(download(font["url"].format(version=version)))
        return
    with zipfile.ZipFile(io.BytesIO(download(source["archive"].format(version=version)))) as archive:
        for font in source["files"]:
            member = font["member"].format(version=version)
            if member not in archive.namelist():
                sys.exit(f"{source['name']} {version} does not contain {member}")
            font["sha256"] = checksum(archive.read(member))


def update_osv_scanner():
    text = read(SCAN)
    repository, tag = OSV_IMAGE.search(text).groups()
    token = json.loads(download(f"https://ghcr.io/token?scope=repository:{repository}:pull"))["token"]
    image = download(f"https://ghcr.io/v2/{repository}/manifests/{tag}", Authorization=f"Bearer {token}", Accept=MULTI_PLATFORM_IMAGE)
    (ROOT / SCAN).write_text(OSV_IMAGE.sub(f"{repository}:{tag}@sha256:{checksum(image)}", text), encoding="utf-8")


def mentions(pin):
    """Yields the files, a pattern that finds the version in them, and the correct text."""
    name, version = pin["name"], pin["version"]
    if "archives" not in pin:
        yield [NOTICES], rf"(?m)^(\| {re.escape(name)}\b[^|]*\|) [^|]+ \|", rf"\g<1> {version} |"
        return
    repository, tag = pin["repository"], pin["tag"].format(version=version)
    yield GUIDES, rf"\b{name} \d+(\.\d+)+", f"{name} {version}"
    if "windows-amd64" in pin["archives"]:
        yield ["docs/command-line.md"], rf"(winget install .*\.{name} --version) \S+", rf"\g<1> {version}"
    yield [NOTICES], rf"\[{repository}, tag [^]]+\]\([^)]+\)", f"[{repository}, tag {tag}](https://github.com/{repository}/tree/{quote(tag)})"
    yield [PROGRAM], rf'\{{"{name.lower()}", "[^"]+"', f'{{"{name.lower()}", "{version}"'


def with_versions(pins):
    texts = {path: read(path) for path in [*GUIDES, PROGRAM]}
    for pin in pins:
        for paths, pattern, correct in mentions(pin):
            found = 0
            for path in paths:
                texts[path], count = re.subn(pattern, correct, texts[path])
                found += count
            if not found:
                sys.exit(f"the version of {pin['name']} is not in {', '.join(paths)}")
    return texts


def check(lists):
    texts = with_versions(pin for pins in lists.values() for pin in pins)
    if outdated := [path for path, text in texts.items() if text != read(path)]:
        sys.exit(f"other versions than in {', '.join(PIN_FILES)}: {', '.join(outdated)}")
    for tool in ("Pandoc", "Typst"):
        libraries(tool)
    print("ok versions")


def update(lists, name):
    found = [(path, pin) for path, pins in lists.items() for pin in pins if pin["name"] == name]
    if len(found) != 1:
        sys.exit(f"{name} is not in {', '.join(PIN_FILES)}")
    [(path, pin)] = found
    (update_program if "archives" in pin else update_font)(pin)
    texts = with_versions([pin]) | {path: json.dumps(lists[path], indent=2, ensure_ascii=False) + "\n"}
    for changed, text in texts.items():
        if text != read(changed):
            (ROOT / changed).write_text(text, encoding="utf-8")
            print("updated", changed)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    lists = {path: json.loads(read(path)) for path in PIN_FILES}
    if sys.argv[1] == "--check":
        check(lists)
    elif sys.argv[1] == "OSV Scanner":
        update_osv_scanner()
    else:
        update(lists, sys.argv[1])


if __name__ == "__main__":
    main()
