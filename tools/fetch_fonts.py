"""Downloads the fonts listed in assets/fonts.json into assets/fonts: python3 tools/fetch_fonts.py"""
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TARGET = ASSETS / "fonts"


def is_current(font):
    path = TARGET / font["file"]
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == font["sha256"]


def download(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def install(font, data):
    if hashlib.sha256(data).hexdigest() != font["sha256"]:
        sys.exit(f"wrong checksum for {font['file']}, nothing was installed for it")
    partial = TARGET / f"{font['file']}.part"
    partial.write_bytes(data)
    partial.replace(TARGET / font["file"])


def main():
    TARGET.mkdir(exist_ok=True)
    for source in json.loads((ASSETS / "fonts.json").read_text(encoding="utf-8")):
        version = source["version"]
        missing = [font for font in source["files"] if not is_current(font)]
        if not missing:
            print("ok        ", source["name"], version)
            continue
        print("downloading", source["name"], version, flush=True)
        if "archive" in source:
            with zipfile.ZipFile(io.BytesIO(download(source["archive"].format(version=version)))) as archive:
                for font in missing:
                    install(font, archive.read(font["member"].format(version=version)))
        else:
            for font in missing:
                install(font, download(font["url"].format(version=version)))


if __name__ == "__main__":
    main()
