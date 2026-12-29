"""Tests the command line with all documents: python3 tests/cli.py COMMAND [--backend typst|latex] [--filter TEXT] [--keep DIR]"""
import argparse
import concurrent.futures
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = ROOT / "tests" / "documents"
EXISTING = "an existing file"


def pdf_info(pdf):
    text = subprocess.run(["pdfinfo", pdf], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout
    return dict(re.findall(r"^([^:]+):\s*(.*)$", text, re.M))


def check_pdf(case, backend, pdf):
    subprocess.run(["qpdf", "--check", pdf], capture_output=True, check=True)
    info = pdf_info(pdf)
    if int(info["Pages"]) < case.get("minPages", 1):
        yield f"only {info['Pages']} pages"
    if "title" in case and info.get("Title") != case["title"]:
        yield f"title is {info.get('Title')!r}"
    if "pageSize" in case:
        size = [float(n) * 25.4 / 72 for n in re.findall(r"[\d.]+", info["Page size"])[:2]]
        if any(abs(a - b) > 0.5 for a, b in zip(size, case["pageSize"])):
            yield f"page size is {size}"
    if "attachments" in case:
        listed = subprocess.run(["qpdf", "--list-attachments", pdf], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout
        names = sorted(line.split(" -> ")[0] for line in listed.splitlines())
        if names != case["attachments"]:
            yield f"attachments are {names}"
    boxes = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout
    for page in re.split(r"<page ", boxes)[1:]:
        width = float(re.match(r'width="([\d.]+)"', page)[1])
        if any(float(x) > width - 10 for x in re.findall(r'xMax="([\d.]+)"', page)):
            yield "text runs off the page"
            break
    fonts = subprocess.run(["pdffonts", pdf], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout.splitlines()[2:]
    for wanted in case.get("fonts", []) + case.get("backendFonts", {}).get(backend, []):
        if not any(wanted in line for line in fonts):
            yield f"font {wanted} is not used"
    if "maxPages" in case and int(info["Pages"]) > case["maxPages"]:
        yield f"{info['Pages']} pages instead of at most {case['maxPages']}"
    if "samePage" in case:
        pages = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout.split("\f")
        first, second, count = case["samePage"]
        for number in range(1, count + 1):
            wanted = f"{first}{number:02}", f"{second}{number:02}"
            if not any(all(text in page for text in wanted) for page in pages):
                yield f"not on the same page: {' and '.join(wanted)}"
    if case.get("text") or case.get("notText"):
        text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, encoding="utf-8", errors="replace", check=True).stdout
        for unwanted in case.get("notText", []):
            if unwanted in text:
                yield f"unexpected text: {unwanted}"
        for wanted in case.get("text", []):
            if wanted not in text:
                yield f"text is missing: {wanted}"
    if any(not re.search(r"\byes\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+$", line) for line in fonts):
        yield "a font is not embedded"


def run_doctor(command, backend, case):
    args = [backend if arg == "@backend" else arg for arg in case["doctor"]]
    result = subprocess.run([*command, "doctor", *args], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=600)
    problems = []
    if result.returncode != case["exit"]:
        problems.append(f"exit {result.returncode} instead of {case['exit']}: {result.stderr.strip()[-600:]}")
    other = {"typst": "tectonic", "latex": "typst"}[backend]
    if case["exit"] == 0 and ("ok pandoc" not in result.stdout or f"ok {other}" in result.stdout):
        problems.append(f"stdout is {result.stdout!r}")
    return f"{backend}: {case['id']}", problems


def run_case(command, backend, case, out_dir):
    if "doctor" in case:
        return run_doctor(command, backend, case)
    pdf = out_dir / f"{case['id'].replace('/', '-')}-{backend}.pdf"
    source, output = DOCUMENTS / case["input"], ["--output", str(pdf)]
    if "copyAs" in case:
        # Without --output, the PDF has to appear next to the input.
        folder = Path(tempfile.mkdtemp(dir=out_dir))
        source, output = shutil.copyfile(source, folder / case["copyAs"]), []
        pdf = source.with_suffix(".pdf")
    pdf.unlink(missing_ok=True)
    if case.get("outputExists"):
        pdf.write_text(EXISTING)
    args = [a.replace("@documents", str(DOCUMENTS)) for a in case["args"]]
    result = subprocess.run([*command, str(source), "--backend", backend, *output, *args],
                            input=case.get("stdin", ""), capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    problems = []
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", result.stdout + result.stderr):
        problems.append(f"output contains control characters: {result.stderr!r}")
    if result.returncode != case["exit"]:
        problems.append(f"exit {result.returncode} instead of {case['exit']}: {result.stderr.strip()[-600:]}")
    elif case["exit"] == 0:
        try:
            problems += check_pdf(case, backend, pdf)
        except (subprocess.CalledProcessError, FileNotFoundError) as error:
            problems.append(f"PDF check failed: {error}")
        if case.get("stderr", "") not in result.stderr:
            problems.append(f"stderr is {result.stderr.strip()!r}")
        if "could not represent" in result.stderr:
            problems.append(f"missing glyphs: {result.stderr.strip()[-400:]}")
    else:
        if case.get("outputExists"):
            if not pdf.exists() or pdf.read_bytes() != EXISTING.encode():
                problems.append("the existing file was changed")
        elif pdf.exists():
            problems.append("a failed run left a PDF behind")
        if not result.stderr.strip():
            problems.append("no error message")
    return f"{backend}: {case['id']}", problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--backend", choices=["typst", "latex"])
    parser.add_argument("--filter", default="")
    parser.add_argument("--keep", type=Path)
    options = parser.parse_args()
    command = shlex.split(options.command)
    if Path(command[0]).is_file():
        command[0] = str(Path(command[0]).absolute())
    cases = [c for c in json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8")) if options.filter in c["id"]]
    backends = [options.backend] if options.backend else ["typst", "latex"]
    with tempfile.TemporaryDirectory() as temporary, concurrent.futures.ThreadPoolExecutor(4) as pool:
        out_dir = options.keep or Path(temporary)
        out_dir.mkdir(parents=True, exist_ok=True)
        jobs = [pool.submit(run_case, command, b, c, out_dir) for b in backends for c in cases]
        results = [job.result() for job in jobs]
    failures = [(name, problems) for name, problems in results if problems]
    for name, problems in failures:
        print("FAIL", name, *problems, sep="\n     ")
    print(f"{len(results) - len(failures)} of {len(results)} passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
