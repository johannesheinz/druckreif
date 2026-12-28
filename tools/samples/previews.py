"""Draws one preview picture per theme from the one-page sample PDFs. Part of build.py."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES, ASSETS = ROOT / "build" / "samples", ROOT / "assets"
A4_WIDTH_MM, A4_HEIGHT_MM, A4_WIDTH_PT = 210, 297, 595.28

THEMES = {
    "modern": ("Modern", "Airy, with an accent color. For screen and print.", "#E4E7F6"),
    "technical": ("Technical", "Dense, with monospaced headings, line numbers and grid tables. For manuals and API docs.", "#DCE9E2"),
    "minimal": ("Minimal", "Swiss restraint: one typeface, black, and a touch of red.", "#ECEBE8"),
    "academic": ("Academic", "Justified serif text, centered title, mirrored margins. For papers and reports.", "#E6E7EB"),
    "classic-book": ("Classic Book", "A title page, warm serifs and wide margins. For long reads.", "#EDE4D3"),
}


def millimetres(length):
    return float(length.removesuffix("mm"))


def text_edges(page):
    """Left and right margin as fractions of the page width. In two-sided themes page 2 is a left-hand page."""
    inside = (millimetres(page["margins"]["inside"]) + millimetres(page["bindingOffset"])) / A4_WIDTH_MM
    outside = millimetres(page["margins"]["outside"]) / A4_WIDTH_MM
    return (outside, inside) if page["twoSided"] and page["contentPage"] == 2 else (inside, outside)


def word_top(pdf, page, word):
    boxes = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"],
                           capture_output=True, encoding="utf-8", check=True).stdout
    return float(re.search(rf'yMin="([\d.]+)"[^>]*>{word}<', boxes)[1]) / A4_WIDTH_PT


def sheet(pdf, page, width):
    shadow = "".join(
        f"place(dx: {-i * 0.35}mm, dy: {0.9 - i * 0.35}mm, rect(width: {width + i * 0.7}mm, height: {width * A4_HEIGHT_MM / A4_WIDTH_MM + i * 0.7}mm, "
        f"radius: {i * 0.35}mm, fill: rgb(20, 25, 40, 4)));" for i in range(1, 9))
    return f'box({{ {shadow} box(fill: white, image("/{pdf.name}", page: {page}, width: {width}mm)) }})'


def picture(theme):
    name, description, background = THEMES[theme]
    settings = json.loads((ASSETS / "themes" / f"{theme}.json").read_text())
    fonts, colors = settings["fonts"], settings["colors"]
    pdf = SAMPLES / f"one-pager-{theme}-typst.pdf"
    content_page = 2 if settings["titleBlock"]["separatePage"] else 1
    if content_page == 2:
        pages = f"#place(dx: 34mm, dy: 11mm, {sheet(pdf, 2, 92)})\n#place(dx: 11mm, dy: 45mm, {sheet(pdf, 1, 84)})"
    else:
        pages = f"#place(dx: 11mm, dy: 11mm, {sheet(pdf, 1, 112)})"

    crop_width, padding = 119, 7
    left, right = text_edges({**settings["page"], "contentPage": content_page})
    zoom = (crop_width - 2 * padding) / (1 - left - right)
    top, bottom = (word_top(pdf, content_page, word) * zoom for word in ("Code", "Formulas"))
    crop_height = bottom - top + padding - 1
    content_top = top - 0.5
    used = list(dict.fromkeys([fonts["heading"], fonts["body"], fonts["code"]]))
    return f"""
#set page(width: 270mm, height: 180mm, margin: 0mm, fill: rgb("{background}"))
#set text(fill: rgb("{colors['heading']}"))
{pages}
#place(dx: 137mm, dy: 15mm, box(width: {crop_width}mm, {{
  set par(leading: 0.55em, spacing: 6mm)
  text(font: "{fonts['heading']}", size: 36pt, weight: "bold")[{name}]
  parbreak()
  text(font: "{fonts['body']}", size: 13pt)[{description}]
  parbreak()
  text(font: "{fonts['code']}", size: 9.5pt, fill: rgb("{colors['accent']}"))[{' · '.join(used)}]
}}))
#place(dx: 137mm, dy: {180 - 11 - crop_height}mm, box(width: {crop_width}mm, height: {crop_height}mm, fill: white, radius: 2mm,
  place(dy: {padding - 1.5}mm, box(width: {crop_width}mm, height: {bottom - content_top - 1}mm, clip: true,
    place(dx: {padding - left * zoom}mm, dy: {-content_top}mm, image("/{pdf.name}", page: {content_page}, width: {zoom}mm, height: {zoom * A4_HEIGHT_MM / A4_WIDTH_MM}mm))))))
"""


def main():
    target = ROOT / "docs" / "themes"
    target.mkdir(exist_ok=True)
    for theme in THEMES:
        with tempfile.NamedTemporaryFile("w", suffix=".typ", dir=SAMPLES, encoding="utf-8") as file:
            file.write(picture(theme))
            file.flush()
            subprocess.run(["typst", "compile", "--ppi", "170", "--root", SAMPLES, "--font-path", ASSETS / "fonts",
                            "--ignore-system-fonts", file.name, target / f"{theme}.png"], check=True)
        print(target / f"{theme}.png")


if __name__ == "__main__":
    main()
