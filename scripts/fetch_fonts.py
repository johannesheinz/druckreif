"""Downloads the fonts listed in shared/fonts.json into shared/fonts: python3 scripts/fetch_fonts.py"""
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

SHARED = Path(__file__).resolve().parent.parent / "shared"
TARGET = SHARED / "fonts"


def is_current(font):
    path = TARGET / font["file"]
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == font["sha256"]


def install(font, data):
    if hashlib.sha256(data).hexdigest() != font["sha256"]:
        sys.exit(f"wrong checksum for {font['file']}, nothing was installed for it")
    partial = TARGET / f"{font['file']}.part"
    partial.write_bytes(data)
    partial.replace(TARGET / font["file"])


def main():
    TARGET.mkdir(exist_ok=True)
    for source in json.loads((SHARED / "fonts.json").read_text(encoding="utf-8")):
        missing = [font for font in source["files"] if not is_current(font)]
        if not missing:
            print("ok        ", source["name"])
            continue
        print("downloading", source["name"], flush=True)
        with urllib.request.urlopen(source["url"], timeout=60) as response:
            download = response.read()
        if "member" in missing[0]:
            with zipfile.ZipFile(io.BytesIO(download)) as archive:
                for font in missing:
                    install(font, archive.read(font["member"]))
        else:
            install(missing[0], download)


if __name__ == "__main__":
    main()
