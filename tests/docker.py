"""Tests the Docker image, which has to be built before: python3 tests/docker.py [IMAGE]"""
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "docker" / "druckreif"
# The container only sees files below the current folder.
OUTPUT = ROOT / "build" / "docker-test"


def run(image, *args, **variables):
    return subprocess.run([WRAPPER, *args], cwd=ROOT, env=os.environ | {"DRUCKREIF_IMAGE": image} | variables,
                          stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")


def is_native(image):
    command = ["docker", "image", "inspect", "--format", "{{.Architecture}}", image]
    architecture = subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()
    return architecture == {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine(), platform.machine())


def check_command_line(image, folder):
    document, pdf = folder / "document.md", folder / "document.pdf"
    document.write_text("# Test\n\nText.\n", encoding="utf-8")

    result = run(image, document)
    if result.returncode != 0 or pdf.stat().st_uid != os.getuid():
        yield f"the PDF does not belong to the user: {result.stderr}"
    if (code := run(image, document, "--output", "/opt/x.pdf").returncode) != 2:
        yield f"writing into the image ends with exit code {code} instead of 2"
    # An emulator for another processor needs more memory than this itself.
    if is_native(image):
        result = run(image, document, "--force", DRUCKREIF_MEMORY="24m")
        if result.returncode != 7 or "was killed" not in result.stderr:
            yield f"too little memory ends with exit code {result.returncode}: {result.stderr}"
    result = run(image, document, "--force", "--backend", "latex")
    if result.returncode != 5 or "tectonic is not installed" not in result.stderr:
        yield f"LaTeX ends with exit code {result.returncode}: {result.stderr}"


def check_local_mcp(image, folder):
    (folder / "mcp.md").write_text("# Test\n", encoding="utf-8")
    messages = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {"name": "render_document", "arguments": {"path": "mcp.md"}}},
    ]
    process = subprocess.Popen([WRAPPER, "mcp"], cwd=folder, env=os.environ | {"DRUCKREIF_IMAGE": image}, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    for message in messages:
        process.stdin.write(json.dumps({"jsonrpc": "2.0"} | message) + "\n")
    process.stdin.flush()
    answers = [process.stdout.readline(), process.stdout.readline()]
    _, errors = process.communicate(timeout=30)
    if process.returncode != 0 or not (folder / "mcp.pdf").is_file():
        yield f"MCP on stdin does not render: {answers} {errors}"


def check_server(image):
    token, port = "a-token-for-the-tests-only", "18080"
    compose = ["docker", "compose", "--project-name", "druckreif-test", "--file", ROOT / "docker" / "compose.yaml"]
    environment = os.environ | {"DRUCKREIF_IMAGE": image, "DRUCKREIF_TOKEN": token, "DRUCKREIF_PORT": port}

    def request(path, data=None, **headers):
        call = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data, headers)
        try:
            with urllib.request.urlopen(call, timeout=60) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        except OSError as error:
            return 0, str(error).encode()

    subprocess.run([*compose, "up", "--detach"], check=True, capture_output=True, env=environment)
    try:
        deadline = time.monotonic() + 20
        while request("/health")[0] != 200:
            if time.monotonic() > deadline:
                logs = subprocess.run([*compose, "logs"], capture_output=True, text=True, env=environment).stdout
                yield f"the server does not start: {logs}"
                return
            time.sleep(0.2)
        document = (ROOT / "tests" / "documents" / "valid" / "handbook.zip").read_bytes()
        form = b'--x\r\nContent-Disposition: form-data; name="document"; filename="handbook.zip"\r\n\r\n' + document + b"\r\n--x--\r\n"
        kind = {"Content-Type": "multipart/form-data; boundary=x"}
        if (status := request("/v1/render", form, **kind)[0]) != 401:
            yield f"without a token, the server answers with status {status}"
        status, body = request("/v1/render", form, Authorization=f"Bearer {token}", **kind)
        if status != 200 or not body.startswith(b"%PDF"):
            yield f"the server does not render: status {status}: {body[:300]}"
    finally:
        subprocess.run([*compose, "down", "--volumes"], check=True, capture_output=True, env=environment)


def main():
    image = sys.argv[1] if len(sys.argv) > 1 else "druckreif"
    shutil.rmtree(OUTPUT, ignore_errors=True)
    OUTPUT.mkdir(parents=True)
    problems = [*check_command_line(image, OUTPUT), *check_local_mcp(image, OUTPUT), *check_server(image)]
    print(*(problems or ["container checks passed"]), sep="\n", flush=True)
    command = [sys.executable, "tests/cli.py", WRAPPER, "--backend", "typst", "--keep", OUTPUT]
    documents = subprocess.run(command, cwd=ROOT, env=os.environ | {"DRUCKREIF_IMAGE": image})
    sys.exit(1 if problems or documents.returncode else 0)


if __name__ == "__main__":
    main()
