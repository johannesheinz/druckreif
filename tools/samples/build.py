"""Renders sample PDFs, the side-by-side PDFs and the theme pictures: python3 tools/samples/build.py COMMAND"""
import subprocess
import sys
from pathlib import Path

import compare
import previews

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "build" / "samples"
INPUTS = ROOT / "tests" / "documents" / "valid"

THEMES_BY_SAMPLE = {
    "code-heavy": ["modern", "technical"],
    "german": ["academic"],
    "handbook": ["classic-book"],
    "math": ["academic"],
    "one-pager": ["academic", "classic-book", "minimal", "modern", "technical"],
    "showcase": ["academic", "classic-book", "minimal", "modern", "technical"],
    "unicode-accents": ["modern"],
    "unicode-chinese": ["modern"],
    "unicode-emoji": ["modern"],
    "unicode-japanese": ["modern"],
    "unicode-mixed": ["modern"],
    "unicode": ["modern"],
    "unicode-russian": ["modern"],
    "wide-tables": ["modern", "technical"],
}


def source(sample):
    package = INPUTS / f"{sample}.zip"
    return package if package.exists() else INPUTS / f"{sample}.md"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    command = Path(sys.argv[1]).resolve()
    SAMPLES.mkdir(parents=True, exist_ok=True)
    for sample, themes in THEMES_BY_SAMPLE.items():
        for theme in themes:
            for backend in ("typst", "latex"):
                output = SAMPLES / f"{sample}-{theme}-{backend}.pdf"
                subprocess.run([command, source(sample), "--theme", theme, "--backend", backend, "--output", output, "--force"], check=True)
    compare.main()
    previews.main()


if __name__ == "__main__":
    main()
