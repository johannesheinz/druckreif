"""Downloads the programs of a list, by default docker/tools.json: python3 docker/fetch_tools.py PLATFORM TARGET [LIST]

PLATFORM is amd64 or arm64 for Linux, or windows-amd64.
"""
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

TOOLS = Path(__file__).resolve().parent / "tools.json"


def download(entry, version):
    url = entry["url"].format(version=version)
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        sys.exit(f"wrong checksum for {url}")
    return data


def install(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(0o755 if path.parent.name == "bin" else 0o644)


def unpack(data, wanted):
    if data.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                if PurePosixPath(name).name in wanted:
                    yield PurePosixPath(name).name, archive.read(name)
        return
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            name = PurePosixPath(member.name).name
            if member.isfile() and name in wanted:
                yield name, archive.extractfile(member).read()


def main():
    architecture, target = sys.argv[1], Path(sys.argv[2])
    tools = Path(sys.argv[3]) if len(sys.argv) > 3 else TOOLS
    for tool in json.loads(tools.read_text(encoding="utf-8")):
        version = tool["version"]
        print("downloading", tool["name"], version, flush=True)
        wanted = dict(tool["members"])
        for name, data in unpack(download(tool["archives"][architecture], version), {*wanted, *(f"{name}.exe" for name in wanted)}):
            program = name.removesuffix(".exe")
            install(target / (wanted.pop(program) + name.removeprefix(program)), data)
        if wanted:
            sys.exit(f"{tool['name']} does not contain {', '.join(wanted)}")
        for file in tool["files"]:
            install(target / file["target"], download(file, version))


if __name__ == "__main__":
    main()
