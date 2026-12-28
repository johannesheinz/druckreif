"""Draws one preview picture per theme from samples/one-pager-*-typst.pdf: python3 samples/previews.py"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

SAMPLES = Path(__file__).resolve().parent
SHARED = SAMPLES.parent / "shared"
A4_WIDTH_MM, A4_HEIGHT_MM, A4_WIDTH_PT = 210, 297, 595.28

THEMES = {
    "modern": ("Modern", "Clean and airy, with an accent color. For screen and print.", "#E4E7F6"),
    "technical": ("Technical", "Numbered headings and code lines, striped tables. For manuals and API docs.", "#DFE8F1"),
    "minimal": ("Minimal", "Swiss restraint: one typeface, black, and a touch of red.", "#ECEBE8"),
    "academic": ("Academic", "Justified serif text, centered title, mirrored margins. For papers and reports.", "#E6E7EB"),
    "classic-book": ("Classic Book", "A title page, warm serifs and wide margins. For long reads.", "#EDE4D3"),
}


def millimetres(length):
    return float(length.removesuffix("mm"))


def text_left(page):
    """Left edge of the text as a fraction of the page width. In two-sided themes page 2 is a left-hand page."""
    margins = page["margins"]
    if page["twoSided"] and page["contentPage"] == 2:
        return millimetres(margins["outside"]) / A4_WIDTH_MM
    return (millimetres(margins["inside"]) + millimetres(page["bindingOffset"])) / A4_WIDTH_MM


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
    settings = json.loads((SHARED / "themes" / f"{theme}.json").read_text())
    fonts, colors = settings["fonts"], settings["colors"]
    pdf = SAMPLES / f"one-pager-{theme}-typst.pdf"
    content_page = 2 if settings["titleBlock"]["separatePage"] else 1
    if content_page == 2:
        pages = f"#place(dx: 34mm, dy: 11mm, {sheet(pdf, 2, 92)})\n#place(dx: 11mm, dy: 45mm, {sheet(pdf, 1, 84)})"
    else:
        pages = f"#place(dx: 11mm, dy: 11mm, {sheet(pdf, 1, 112)})"

    zoom, crop_width, crop_height = 186, 119, 92
    left = text_left({**settings["page"], "contentPage": content_page})
    dx, dy = 6 - left * zoom, 4.5 - word_top(pdf, content_page, "Code") * zoom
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
#place(dx: 137mm, dy: {180 - 11 - crop_height}mm, box(width: {crop_width}mm, height: {crop_height}mm, fill: white, radius: 2mm, clip: true,
  place(dx: {dx}mm, dy: {dy}mm, image("/{pdf.name}", page: {content_page}, width: {zoom}mm, height: {zoom * A4_HEIGHT_MM / A4_WIDTH_MM}mm))))
"""


def main():
    target = SAMPLES / "preview"
    target.mkdir(exist_ok=True)
    for theme in THEMES:
        with tempfile.NamedTemporaryFile("w", suffix=".typ", dir=SAMPLES, encoding="utf-8") as file:
            file.write(picture(theme))
            file.flush()
            subprocess.run(["typst", "compile", "--ppi", "170", "--root", SAMPLES, "--font-path", SHARED / "fonts",
                            "--ignore-system-fonts", file.name, target / f"{theme}.png"], check=True)
        print(target / f"{theme}.png")


if __name__ == "__main__":
    main()
