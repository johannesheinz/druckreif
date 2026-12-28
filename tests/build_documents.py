"""Builds the images and ZIP packages of the test documents. Run it from anywhere: python3 tests/build_documents.py"""
import stat
import struct
import zipfile
import zlib
from pathlib import Path

DOCUMENTS = Path(__file__).resolve().parent / "documents"
VALID, INVALID = DOCUMENTS / "valid", DOCUMENTS / "invalid"


def png(width, height, pixel):
    rows = b"".join(b"\0" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def diagram(x, y):
    for left in (20, 260, 500):
        if left <= x < left + 160 and 60 <= y < 160:
            edge = x < left + 3 or x >= left + 157 or y < 63 or y >= 157
            return (11, 92, 173) if edge else (226, 236, 247)
    if 108 <= y < 112 and 180 <= x < 500:
        return (60, 60, 60)
    return (255, 255, 255)


def gradient(x, y):
    return (40 + x * 180 // 800, 90 + y * 120 // 500, 170)


def package(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            info = name if isinstance(name, zipfile.ZipInfo) else zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)


def handbook():
    parts = ["---\ntitle: Platform Handbook\nauthor: Documentation Team\ntoc: true\n---\n"]
    text = (
        "The platform stores each event once and sends it to every service that has asked for it. "
        "When a service is down, the events wait in a queue until it is back, so that nothing is lost. "
        "This is why a consumer has to accept the same event more than once and still give the same result. "
    )
    for chapter in range(1, 13):
        parts.append(f"# Chapter {chapter}: Service {chapter}\n\n{text * 3}\n")
        for section in range(1, 6):
            parts.append(f"## Section {chapter}.{section}\n\n{text * 4}\n\n{text * 3}\n")
            parts.append("- Check the queue\n- Check the consumer\n- Check the log\n")
            if section % 2:
                parts.append("```python\ndef handle(event: Event) -> None:\n    if seen(event.id):\n        return\n    apply(event)\n```\n")
            else:
                parts.append("| Setting | Value |\n|---|--:|\n| Retries | 5 |\n| Timeout | 30 s |\n")
        parts.append(f"![Data flow of service {chapter}](images/flow.png){{width=70%}}\n")
    return "\n".join(parts)


def main():
    flow, photo = png(680, 220, diagram), png(800, 500, gradient)
    architecture = (VALID / "architecture.src.md").read_text()
    package(VALID / "architecture.zip", [("document.md", architecture), ("images/flow.png", flow), ("images/deep/my photo.png", photo)])
    package(VALID / "attachments.zip", [("document.md", "# Report\n\nThe data is attached to this PDF.\n"), ("attachments/data.csv", "a,b\n1,2\n"), ("attachments/config.yaml", "a: 1\n")])
    package(VALID / "other-name.zip", [("notes.md", "# Notes\n\nThe only Markdown file in the root.\n"), ("docs/ignored.md", "Not in the root\n")])
    package(VALID / "showcase.zip", [("document.md", (VALID / "showcase.src.md").read_text()), ("images/flow.png", flow)])
    package(VALID / "handbook.zip", [("document.md", handbook()), ("images/flow.png", flow)])

    ok = ("document.md", "# X\n")
    link = zipfile.ZipInfo("secret.png")
    link.create_system, link.external_attr = 3, (stat.S_IFLNK | 0o777) << 16
    package(INVALID / "traversal.zip", [ok, ("../evil.txt", "x")])
    package(INVALID / "absolute-path.zip", [ok, ("/tmp/evil.txt", "x")])
    package(INVALID / "backslash-path.zip", [ok, ("..\\evil.txt", "x")])
    package(INVALID / "symlink.zip", [("document.md", "![x](secret.png)\n"), (link, "/etc/passwd")])
    package(INVALID / "case-collision.zip", [ok, ("a.txt", "1"), ("A.txt", "2")])
    package(INVALID / "no-markdown.zip", [("readme.txt", "x")])
    package(INVALID / "two-markdown-files.zip", [("a.md", "a"), ("b.md", "b")])
    package(INVALID / "bad-attachment-name.zip", [ok, ("attachments/a(b).txt", "x")])
    package(INVALID / "attachment-case-collision.zip", [ok, ("attachments/a/data.csv", "1"), ("attachments/b/DATA.csv", "2")])
    package(INVALID / "inner-traversal.zip", [ok, ("a/../b.txt", "x")])
    package(INVALID / "too-many-files.zip", [ok] + [(f"f/{i}", "") for i in range(1001)])
    package(INVALID / "bomb.zip", [ok, ("zeros.bin", bytes(210 << 20))])


if __name__ == "__main__":
    main()
