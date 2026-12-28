"""Puts the Typst and LaTeX version of each sample side by side. Part of build.py."""
import re
import subprocess
import tempfile
from pathlib import Path

SAMPLES = Path(__file__).resolve().parents[2] / "build" / "samples"


def page_count(pdf):
    info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", info, re.M)[1])


def cell(pdf, page, pages):
    return f'image("/{pdf.name}", page: {page}, width: 100%)' if page <= pages else "[]"


def main():
    target = SAMPLES / "compare"
    target.mkdir(exist_ok=True)
    for typst_pdf in sorted(SAMPLES.glob("*-typst.pdf")):
        name = typst_pdf.name.removesuffix("-typst.pdf")
        latex_pdf = SAMPLES / f"{name}-latex.pdf"
        left, right = page_count(typst_pdf), page_count(latex_pdf)
        rows = [
            f'#grid(columns: (1fr, 1fr), gutter: 6mm, [Typst, page {n}], [LaTeX, page {n}], '
            f'box(stroke: 0.5pt + gray, {cell(typst_pdf, n, left)}), box(stroke: 0.5pt + gray, {cell(latex_pdf, n, right)}))'
            for n in range(1, max(left, right) + 1)
        ]
        source = "#set page(width: 440mm, height: auto, margin: 7mm)\n" + "\n#pagebreak()\n".join(rows)
        with tempfile.NamedTemporaryFile("w", suffix=".typ", dir=SAMPLES) as file:
            file.write(source)
            file.flush()
            subprocess.run(["typst", "compile", "--root", SAMPLES, file.name, target / f"{name}.pdf"], check=True)
        print(target / f"{name}.pdf")


if __name__ == "__main__":
    main()
