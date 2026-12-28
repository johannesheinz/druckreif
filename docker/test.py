"""Tests the images, which have to be built before: python3 docker/test.py [IMAGE...]"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "docker" / "druckreif"
# The container only sees files below the current folder.
OUTPUT = ROOT / "docker" / "test-output"
IMAGES = {
    "druckreif-golang": ["typst", "latex"],
    "druckreif-rust": ["typst", "latex"],
    "druckreif-golang-typst": ["typst"],
    "druckreif-rust-typst": ["typst"],
}


def run(image, *args, **variables):
    return subprocess.run([WRAPPER, *args], cwd=ROOT, env=os.environ | {"DRUCKREIF_IMAGE": image} | variables,
                          stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")


def check(image, backends, folder):
    document, pdf = folder / "document.md", folder / "document.pdf"
    document.write_text("# Test\n\nText.\n", encoding="utf-8")

    result = run(image, document)
    if result.returncode != 0 or pdf.stat().st_uid != os.getuid():
        yield f"the PDF does not belong to the user: {result.stderr}"
    if (code := run(image, document, "--output", "/opt/x.pdf").returncode) != 2:
        yield f"writing into the image ends with exit code {code} instead of 2"
    if (code := run(image, document, "--force", DRUCKREIF_MEMORY="16m").returncode) != 7:
        yield f"too little memory ends with exit code {code} instead of 7"
    if "latex" not in backends:
        result = run(image, document, "--force", "--backend", "latex")
        if result.returncode != 5 or "tectonic is not installed" not in result.stderr:
            yield f"LaTeX ends with exit code {result.returncode}: {result.stderr}"


def main():
    images = sys.argv[1:] or list(IMAGES)
    failed = False
    for image in images:
        folder = OUTPUT / image
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        problems = list(check(image, IMAGES[image], folder))
        print(image, *(problems or ["container checks passed"]), sep="\n  ", flush=True)
        failed |= bool(problems)
        for backend in IMAGES[image]:
            command = [sys.executable, "conformance/run.py", WRAPPER, "--backend", backend, "--keep", folder]
            failed |= subprocess.run(command, cwd=ROOT, env=os.environ | {"DRUCKREIF_IMAGE": image}).returncode != 0
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
