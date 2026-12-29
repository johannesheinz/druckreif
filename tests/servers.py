"""Tests the HTTP API and the MCP servers of one implementation: python3 tests/servers.py COMMAND [--filter TEXT]"""
import argparse
import base64
import concurrent.futures
import contextlib
import http.client
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = ROOT / "tests" / "documents"
TOKEN = "a-token-for-the-tests-only"
STATUS = {2: 400, 3: 422, 4: 422, 5: 500, 6: 500, 7: 413}
TESTS = []


def test(function):
    TESTS.append(function)
    return function


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def pages(pdf):
    """The pictures of all pages, because two PDFs with the same pages differ in their dates and IDs."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path / "x.pdf").write_bytes(pdf)
        subprocess.run(["pdftoppm", "-r", "40", path / "x.pdf", path / "page"], check=True, capture_output=True)
        return [file.read_bytes() for file in sorted(path.glob("page*"))]


class Program:
    def __init__(self, command, folder):
        self.command, self.folder = command, folder
        self.temporary = folder / "tmp"
        self.temporary.mkdir()
        self.foreign = set()
        self.environment = {**os.environ, "TMPDIR": str(self.temporary), "TMP": str(self.temporary), "TEMP": str(self.temporary), "XDG_CONFIG_HOME": str(folder / "config")}
        self.environment.pop("DRUCKREIF_TOKEN", None)

    def render(self, source, *args):
        """The PDF that the command line makes from the same document."""
        target = self.folder / f"{uuid.uuid4()}.pdf"
        subprocess.run([*self.command, str(source), "--output", str(target), *args], check=True, capture_output=True, env=self.environment)
        return target.read_bytes()

    def run(self, *args, **environment):
        return subprocess.run([*self.command, *args], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=30,
                              env=self.environment | environment)

    def leftovers(self):
        """Files that are still there after some time. The answer arrives a moment before the server has cleaned up."""
        deadline = time.monotonic() + 5
        while True:
            left = sorted(path.name for path in self.temporary.glob("druckreif-*") if not path.name.startswith("druckreif-store-") and path not in self.foreign)
            if not left or time.monotonic() > deadline:
                return left
            time.sleep(0.05)

    @contextlib.contextmanager
    def serve(self, *args, token=None):
        environment = self.environment | ({"DRUCKREIF_TOKEN": token} if token else {})
        process = subprocess.Popen([*self.command, "serve", "--listen", "127.0.0.1:0", *args], stdin=subprocess.DEVNULL,
                                   stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, encoding="utf-8", env=environment)
        try:
            line = process.stderr.readline()
            match = re.search(r"listening on http://127\.0\.0\.1:(\d+)", line)
            expect(match, f"the server does not start: {line!r}")
            server = Server(int(match[1]), token)
            yield server
        finally:
            process.send_signal(signal.SIGTERM)
            try:
                _, log = process.communicate(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        server.log = log
        expect(process.returncode == 0, f"exit {process.returncode} after SIGTERM: {log[-400:]}")
        expect(set(self.temporary.glob("druckreif-*")) == self.foreign, "the server left temporary files behind")


class Server:
    def __init__(self, port, token):
        self.port, self.token = port, token

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        headers = dict(headers or {})
        if self.token:
            headers.setdefault("Authorization", f"Bearer {self.token}")
        try:
            connection.request(method, path, body, headers)
            answer = connection.getresponse()
            return answer.status, answer.headers, answer.read()
        finally:
            connection.close()

    def form(self, path, fields, headers=None):
        body, kind = encode_form(fields)
        return self.request("POST", path, body, {"Content-Type": kind} | (headers or {}))

    def render(self, source, **fields):
        return self.form("/v1/render", [("document", source), *fields.items()])

    def mcp(self, method, params=None):
        message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
        status, _, body = self.request("POST", "/mcp", json.dumps(message), {
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"})
        expect(status == 200, f"MCP answers with status {status}: {body[:300]}")
        return json.loads(body)["result"]

    def tool(self, name, **arguments):
        return self.mcp("tools/call", {"name": name, "arguments": arguments})


def encode_form(fields):
    boundary, body = uuid.uuid4().hex, b""
    for name, value in fields:
        name_and_file = f'name="{name}"'
        if isinstance(value, Path):
            name_and_file += f'; filename="{value.name}"'
            value = value.read_bytes()
        elif isinstance(value, tuple):
            name_and_file += f'; filename="{value[0]}"'
            value = value[1]
        else:
            value = value.encode()
        body += f"--{boundary}\r\nContent-Disposition: form-data; {name_and_file}\r\n\r\n".encode() + value + b"\r\n"
    return body + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


class LocalMCP:
    def __init__(self, program, folder, *args):
        self.process = subprocess.Popen([*program.command, "mcp", "--folder", str(folder), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, encoding="utf-8", env=program.environment)
        self.count = 0
        self.info = self.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
        self.send({"method": "notifications/initialized"})

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            code = self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
            raise
        finally:
            self.process.stdout.close()
            self.process.stderr.close()
        expect(code == 0, f"exit {code} when the client leaves")

    def send(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0"} | message) + "\n")
        self.process.stdin.flush()

    def call(self, method, params):
        self.count += 1
        self.send({"id": self.count, "method": method, "params": params})
        while True:
            answer = json.loads(self.process.stdout.readline())
            if answer.get("id") == self.count:
                expect("result" in answer, f"{method} fails: {answer}")
                return answer["result"]

    def tool(self, name, **arguments):
        return self.call("tools/call", {"name": name, "arguments": arguments})


def message_of(result):
    return " ".join(part.get("text", "") for part in result["content"])


def expect_tool_error(result, text):
    expect(result.get("isError"), f"no error: {result}")
    expect(text in message_of(result), f"the error is {message_of(result)!r}, not {text!r}")


def expect_error(answer, status, exit_code=None):
    expect(answer[0] == status, f"status {answer[0]} instead of {status}: {answer[2][:300]}")
    error = json.loads(answer[2])
    expect(error["message"], "the error has no message")
    expect(error.get("exitCode") == exit_code, f"exit code {error.get('exitCode')} instead of {exit_code}")
    expect("druckreif-" not in error["message"], f"the message shows a temporary folder: {error['message']}")


@test
def http_renders_like_the_command_line(program):
    theme = DOCUMENTS / "themes" / "valid-a5.json"
    with program.serve() as server:
        for source, args, fields in [
            (DOCUMENTS / "valid/readme.md", [], {}),
            (DOCUMENTS / "valid/handbook.zip", ["--theme", "classic-book"], {"theme": "classic-book"}),
            (DOCUMENTS / "valid/attachments.zip", ["--theme", str(theme)], {"themeFile": theme}),
            (DOCUMENTS / "valid/german.md", ["--title", "Größe", "--author", "A", "--date", "heute", "--lang", "de", "--toc"],
             {"title": "Größe", "author": "A", "date": "heute", "lang": "de", "toc": "true"}),
        ]:
            status, headers, body = server.render(source, **fields)
            expect(status == 200, f"{source.name}: status {status}: {body[:300]}")
            expect(headers["Content-Type"] == "application/pdf", "wrong content type")
            expect(source.stem in headers["Content-Disposition"], f"file name is {headers['Content-Disposition']}")
            expect(pages(body) == pages(program.render(source, *args)), f"{source.name}: the pages differ from the command line")
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def http_reports_the_language_estimate(program):
    with program.serve() as server:
        _, headers, _ = server.render(DOCUMENTS / "valid/german.md")
        expect("estimated as de" in (headers["Druckreif-Notice"] or ""), f"notice is {headers['Druckreif-Notice']!r}")


@test
def http_health_and_themes(program):
    with program.serve() as server:
        expect(server.request("GET", "/health")[0] == 200, "not healthy")
        status, _, body = server.request("GET", "/v1/themes")
        themes = json.loads(body)["themes"]
        expect(status == 200 and {theme["name"] for theme in themes} == {"academic", "classic-book", "minimal", "modern", "technical"}, f"themes are {themes}")
        expect(all(theme["description"] for theme in themes), "a theme has no description")
        expect(server.request("GET", "/v1/render")[0] == 405, "GET /v1/render is allowed")
        expect(server.request("GET", "/other")[0] == 404, "an unknown path is not reported")


@test
def http_rejects_every_invalid_document(program):
    cases = [case for case in json.loads((ROOT / "tests" / "cases.json").read_text())
             if case["id"].startswith(("invalid/", "limit/")) and not case["args"] and (DOCUMENTS / case["input"]).is_file()]
    expect(len(cases) > 30, f"only {len(cases)} cases")
    with program.serve() as server:
        for case in cases:
            try:
                expect_error(server.render(DOCUMENTS / case["input"]), STATUS[case["exit"]], case["exit"])
            except AssertionError as error:
                raise AssertionError(f"{case['id']}: {error}") from error
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def http_rejects_wrong_requests(program):
    readme = DOCUMENTS / "valid/readme.md"
    with program.serve() as server:
        for name, answer, status, exit_code in [
            ("no form", server.request("POST", "/v1/render", b"# Text", {"Content-Type": "text/markdown"}), 400, 2),
            ("broken form", server.request("POST", "/v1/render", b"--x\r\nbroken", {"Content-Type": "multipart/form-data; boundary=x"}), 400, 2),
            ("no document", server.form("/v1/render", [("theme", "modern")]), 400, 2),
            ("unknown field", server.render(readme, output="/tmp/x.pdf"), 400, 2),
            ("two documents", server.form("/v1/render", [("document", readme), ("document", readme)]), 400, 2),
            ("wrong backend", server.render(readme, backend="word"), 400, 2),
            ("LaTeX", server.render(readme, backend="latex"), 400, 2),
            ("wrong toc", server.render(readme, toc="yes"), 400, 2),
            ("wrong language", server.render(readme, lang="$x$"), 400, 2),
            ("theme path", server.render(readme, theme=str(ROOT / "assets/themes/modern.json")), 422, 4),
            ("theme with dots", server.render(readme, theme="../themes/modern"), 422, 4),
            ("unknown theme", server.render(readme, theme="none"), 422, 4),
            ("two themes", server.render(readme, theme="modern", themeFile=DOCUMENTS / "themes/valid-a5.json"), 400, 2),
            ("invalid theme file", server.render(readme, themeFile=DOCUMENTS / "themes/invalid-nan.json"), 422, 4),
            ("long field", server.render(readme, title="x" * 20_000), 413, 7),
            ("path as file name", server.form("/v1/render", [("document", ("../../x", b"# x"))]), 422, 3),
        ]:
            try:
                expect_error(answer, status, exit_code)
            except AssertionError as error:
                raise AssertionError(f"{name}: {error}") from error
        status, _, _ = server.form("/v1/render", [("document", ("../../../evil.md", b"# Text"))])
        expect(status == 200, "a path in the file name must be ignored")
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def http_rejects_large_uploads(program):
    with program.serve() as server:
        for size in (51 << 20, 60 << 20):
            try:
                expect_error(server.form("/v1/render", [("document", ("big.md", b"x" * size))]), 413, 7)
            except (BrokenPipeError, ConnectionResetError):
                pass  # The server may close the connection before it has read everything.
        expect(server.render(DOCUMENTS / "valid/readme.md")[0] == 200, "the server does not work any more")
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def http_limits_the_queue(program):
    with program.serve() as server, concurrent.futures.ThreadPoolExecutor(12) as pool:
        answers = list(pool.map(lambda _: server.render(DOCUMENTS / "valid/handbook.zip"), range(12)))
        statuses = sorted(answer[0] for answer in answers)
        expect(set(statuses) == {200, 503}, f"statuses are {statuses}")
        expect(statuses.count(200) >= 5, f"statuses are {statuses}")
        expect(all(answer[1]["Retry-After"] for answer in answers if answer[0] == 503), "Retry-After is missing")
        expect(server.render(DOCUMENTS / "valid/readme.md")[0] == 200, "the queue stays full")


@test
def http_cleans_up_after_a_lost_client(program):
    with program.serve() as server:
        body, kind = encode_form([("document", DOCUMENTS / "valid/handbook.zip")])
        with socket.create_connection(("127.0.0.1", server.port)) as client:
            client.sendall(f"POST /v1/render HTTP/1.1\r\nHost: localhost\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body)
            time.sleep(0.15)
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def http_needs_the_token(program):
    readme = DOCUMENTS / "valid/readme.md"
    with program.serve(token=TOKEN) as server:
        expect(server.render(readme)[0] == 200, "the right token is rejected")
        server.token = None
        expect(server.request("GET", "/health")[0] == 200, "health needs a token")
        for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {TOKEN}"}, {"Authorization": TOKEN}):
            for method, path in (("GET", "/v1/themes"), ("POST", "/v1/render"), ("POST", "/v1/documents"), ("POST", "/mcp"), ("GET", "/other")):
                expect_error(server.request(method, path, headers=headers), 401)


@test
def http_refuses_unsafe_starts(program):
    for args, environment in [
        (["--listen", "0.0.0.0:0"], {}),
        (["--listen", "127.0.0.1:0"], {"DRUCKREIF_TOKEN": "short"}),
        (["--listen", "nowhere"], {}),
        (["--parallel", "0"], {}),
        (["--keep-seconds", "0"], {}),
        (["--public-url", "ftp://x"], {}),
        (["--rate-limit", "-1"], {}),
        (["file.md"], {}),
    ]:
        result = program.run("serve", *args, **environment)
        expect(result.returncode == 2 and result.stderr, f"{args}: exit {result.returncode}: {result.stderr}")


@test
def http_rejects_foreign_web_pages(program):
    body, kind = encode_form([("document", DOCUMENTS / "valid/readme.md")])
    with program.serve() as server:
        for headers in ({"Host": "evil.example"}, {"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            for path in ("/v1/render", "/mcp"):
                status, _, _ = server.request("POST", path, body, {"Content-Type": kind} | headers)
                expect(status == 403, f"{headers} on {path}: status {status}")


@test
def http_log_contains_no_document(program):
    with program.serve() as server:
        server.form("/v1/render", [("document", ("secret-name.md", b"<b>secret-text</b>")), ("title", "secret-title")])
        server.form("/v1/render", [("document", ("secret-name.md", b"# secret-text")), ("title", "secret-title")])
        url = server.tool("render_document", markdown="# secret-text")["structuredContent"]["url"]
        secret = url.rsplit("/", 1)[1]
        server.request("GET", urlsplit(url).path)
    expect("/v1/render" in server.log, f"requests are not logged: {server.log!r}")
    expect("secret" not in server.log and secret not in server.log, f"the log contains private data: {server.log}")


@test
def http_allows_latex_on_request(program):
    readme = DOCUMENTS / "valid/readme.md"
    with program.serve("--allow-latex") as server:
        status, _, body = server.render(readme, backend="latex")
        expect(status == 200, f"status {status}: {body[:300]}")
        expect(pages(body) == pages(program.render(readme, "--backend", "latex")), "the pages differ from the command line")


@test
def hosted_mcp_renders_text_and_uploads(program):
    with program.serve(token=TOKEN) as server:
        tools = {tool["name"]: tool for tool in server.mcp("tools/list")["tools"]}
        expect(set(tools) == {"list_themes", "render_document"}, f"tools are {set(tools)}")
        expect("path" not in tools["render_document"]["inputSchema"]["properties"], "the hosted server offers file access")
        expect(len(server.tool("list_themes")["structuredContent"]["themes"]) == 5, "themes are missing")

        readme, archive = DOCUMENTS / "valid/readme.md", DOCUMENTS / "valid/attachments.zip"
        status, _, body = server.form("/v1/documents", [("document", archive)])
        expect(status == 201, f"upload: status {status}: {body[:300]}")
        for arguments, source in [({"markdown": readme.read_text()}, readme), ({"documentId": json.loads(body)["documentId"]}, archive)]:
            result = server.tool("render_document", theme="technical", **arguments)
            expect(not result.get("isError"), f"error: {message_of(result)}")
            url = urlsplit(result["structuredContent"]["url"])
            expect(url.netloc == f"127.0.0.1:{server.port}", f"the link is {url}")
            status, headers, pdf = Server(server.port, None).request("GET", url.path)
            expect(status == 200 and headers["Content-Type"] == "application/pdf", f"download: status {status}")
            expect(pages(pdf) == pages(program.render(source, "--theme", "technical")), "the pages differ from the command line")
        expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def hosted_mcp_rejects_wrong_calls(program):
    with program.serve() as server:
        document = json.loads(server.form("/v1/documents", [("document", DOCUMENTS / "valid/readme.md")])[2])["documentId"]
        for arguments, text in [
            ({}, "either markdown or documentId"),
            ({"markdown": "# x", "documentId": document}, "either markdown or documentId"),
            ({"documentId": "unknown"}, "unknown or expired"),
            ({"documentId": "../" + document}, "unknown or expired"),
            ({"markdown": "# x", "theme": str(ROOT / "assets/themes/modern.json")}, "unknown theme"),
            ({"markdown": "# x", "backend": "latex"}, "LaTeX is not enabled"),
            ({"markdown": "<b>x</b>"}, "exit code 3"),
        ]:
            expect_tool_error(server.tool("render_document", **arguments), text)
        expect(server.request("GET", f"/v1/results/{document}")[0] == 404, "an upload can be downloaded")
        expect_error(server.form("/v1/documents", [("document", DOCUMENTS / "valid/readme.md"), ("theme", "modern")]), 400, 2)
        expect_error(server.form("/v1/documents", [("document", ("x.exe", b"x"))]), 422, 3)


@test
def hosted_mcp_protects_links_with_a_password(program):
    password = "grüße: 123"
    with program.serve() as server:
        def link():
            result = server.tool("render_document", markdown="# x", password=password)["structuredContent"]
            expect(result["needsPassword"] is True, f"the result is {result}")
            return urlsplit(result["url"]).path

        def download(path, given):
            return server.request("GET", path, headers={"Authorization": "Basic " + base64.b64encode(f"anybody:{given}".encode()).decode()})

        path = link()
        answer = server.request("GET", path)
        expect_error(answer, 401)
        expect(answer[1]["WWW-Authenticate"].startswith("Basic "), "a browser would not ask for the password")
        expect_error(download(path, "wrong-password"), 401)
        status, _, body = download(path, password)
        expect(status == 200 and body.startswith(b"%PDF"), f"the right password is rejected: status {status}")

        path = link()
        statuses = [download(path, f"wrong-{number}")[0] for number in range(10)]
        expect(statuses == [401] * 10, f"statuses are {statuses}")
        expect(download(path, password)[0] == 404, "the link still works after 10 wrong passwords")
        for number in range(12):
            expect(server.request("GET", path := path if number else link())[0] == 401, "a request without a password counts as a wrong one")
        expect(download(path, password)[0] == 200, "requests without a password lock the link")

        for wrong in ("short", "x" * 201):
            expect_tool_error(server.tool("render_document", markdown="# x", password=wrong), "8 to 200 characters")
        result = server.tool("render_document", markdown="# x")["structuredContent"]
        expect(result["needsPassword"] is False, f"the result is {result}")
    expect("wrong-" not in server.log and "123" not in re.sub(r"\d+ ms|\d{4}-\S+", "", server.log), "the log contains a password")


@test
def http_limits_requests_per_client(program):
    def statuses(server, count, **headers):
        return [server.request("GET", "/v1/themes", headers=headers)[0] for _ in range(count)]

    with program.serve("--rate-limit", "5") as server:
        expect(statuses(server, 6) == [200] * 5 + [429], "the limit does not work")
        answer = server.request("GET", "/v1/themes", headers={"X-Forwarded-For": "192.0.2.1"})
        expect_error(answer, 429)
        expect(1 <= int(answer[1]["Retry-After"]) <= 12, f"Retry-After is {answer[1]['Retry-After']}")
        expect(server.request("GET", "/health")[0] == 200, "health is limited")
        expect(server.request("GET", "/v1/results/x")[0] == 429, "links are not limited")
    with program.serve("--rate-limit", "2", "--trust-proxy") as server:
        for last in ("192.0.2.1", "192.0.2.2"):
            got = [server.request("GET", "/v1/themes", headers={"X-Forwarded-For": f"198.51.100.{number}, {last}"})[0] for number in range(3)]
            expect(got == [200, 200, 429], f"statuses behind a proxy are {got}")
    with program.serve(token=TOKEN) as server:
        expect(429 in statuses(server, 70), "a server with a token has no limit")
    with program.serve(token=TOKEN) as server:
        expect(429 in statuses(server, 70, Authorization="Bearer wrong"), "wrong tokens are not limited")
    with program.serve() as server:
        expect(set(statuses(server, 70)) == {200}, "a local server without a token has a limit")
    with program.serve("--rate-limit", "0", token=TOKEN) as server:
        expect(set(statuses(server, 70)) == {200}, "the limit cannot be switched off")


@test
def hosted_mcp_uses_the_public_address(program):
    with program.serve("--public-url", "https://print.example/base/") as server:
        url = server.tool("render_document", markdown="# x")["structuredContent"]["url"]
        expect(url.startswith("https://print.example/base/v1/results/"), f"the link is {url}")


@test
def hosted_mcp_deletes_files(program):
    with program.serve("--keep-seconds", "2") as server:
        document = json.loads(server.form("/v1/documents", [("document", DOCUMENTS / "valid/readme.md")])[2])["documentId"]
        path = urlsplit(server.tool("render_document", documentId=document)["structuredContent"]["url"]).path
        expect(server.request("GET", path)[0] == 200, "the PDF is not there")
        time.sleep(5)
        stored = [file for folder in program.temporary.glob("druckreif-store-*") for file in folder.rglob("*") if file.is_file()]
        expect(stored == [], f"still on disk: {stored}")
        expect(server.request("GET", path)[0] == 404, "the PDF is still there")
        expect_tool_error(server.tool("render_document", documentId=document), "unknown or expired")


@test
def cleanup_leaves_other_files_alone(program):
    for name in ("druckreif-123456", "druckreif-request-123456", "druckreif-store-123456"):
        folder = program.temporary / name
        folder.mkdir()
        (folder / "result.pdf").write_text("foreign")
        os.utime(folder, (0, 0))
        program.foreign.add(folder)
    (program.temporary / "other.pdf").write_text("foreign")
    documents = program.folder / "documents"
    documents.mkdir()
    (documents / "a.md").write_text("# Text")
    (documents / "b.pdf").write_text("foreign")

    with program.serve("--keep-seconds", "1") as server:
        expect(server.render(DOCUMENTS / "valid/readme.md")[0] == 200, "rendering fails")
        expect(server.render(DOCUMENTS / "invalid/raw-html.md")[0] == 422, "an invalid document is accepted")
        server.tool("render_document", markdown="# x")
        time.sleep(2.5)
    with LocalMCP(program, documents) as client:
        client.tool("render_document", path="a.md")
        client.tool("render_document", markdown="<b>x</b>", output="c.pdf")
    program.render(DOCUMENTS / "valid/readme.md")

    for file in [*(folder / "result.pdf" for folder in program.foreign), program.temporary / "other.pdf", documents / "b.pdf"]:
        expect(file.read_text() == "foreign", f"{file} was changed")
    expect(sorted(file.name for file in documents.iterdir()) == ["a.md", "a.pdf", "b.pdf"], "the folder of the documents is not as expected")
    expect((ROOT / "assets/fonts/Inter-Regular.otf").is_file(), "the clean-up followed the link to the fonts")


@test
def hosted_mcp_keeps_links_until_they_expire(program):
    with program.serve() as server:
        path = urlsplit(server.tool("render_document", markdown="# x")["structuredContent"]["url"]).path
        for size, wanted in ((40, 201), (40, 201), (40, 503)):
            expect(server.form("/v1/documents", [("document", ("big.md", b"x" * (size << 20)))])[0] == wanted, "the storage limit does not work")
        for _ in range(3):
            expect(server.request("GET", path)[0] == 200, "a full storage or a download removes the PDF")


@test
def hosted_mcp_limits_the_storage(program):
    with program.serve() as server:
        answers = [server.form("/v1/documents", [("document", ("big.md", b"x" * (40 << 20)))])[0] for _ in range(3)]
        expect(answers == [201, 201, 503], f"statuses are {answers}")


@test
def local_mcp_renders_files_and_text(program):
    folder = program.folder / "documents"
    shutil.copytree(DOCUMENTS / "valid", folder)
    shutil.copy(DOCUMENTS / "themes/valid-a5.json", folder / "theme.json")
    latex = [({"path": "readme.md", "output": "latex.pdf", "backend": "latex"}, "latex.pdf", "readme.md", ["--backend", "latex"])]
    with LocalMCP(program, folder, "--allow-latex") as client:
        expect(client.info["serverInfo"]["name"] == "druckreif", f"server is {client.info}")
        expect({tool["name"] for tool in client.call("tools/list", {})["tools"]} == {"list_themes", "render_document"}, "wrong tools")
        expect(len(client.tool("list_themes")["structuredContent"]["themes"]) == 5, "themes are missing")
        for arguments, output, source, args in [
            ({"path": "readme.md"}, "readme.pdf", "readme.md", []),
            ({"path": str(folder / "handbook.zip"), "output": "images/h.pdf", "theme": "classic-book"}, "images/h.pdf", "handbook.zip", ["--theme", "classic-book"]),
            ({"path": "german.md", "theme": "theme.json", "toc": True}, "german.pdf", "german.md", ["--theme", str(folder / "theme.json"), "--toc"]),
            ({"markdown": (folder / "math.md").read_text(), "output": "text.pdf"}, "text.pdf", "math.md", []),
            *(latex if os.name != "nt" else []),
        ]:
            result = client.tool("render_document", **arguments)
            expect(not result.get("isError"), f"error: {message_of(result)}")
            expect(Path(result["structuredContent"]["pdf"]) == (folder / output).resolve(), f"path is {result['structuredContent']}")
            expect(pages((folder / output).read_bytes()) == pages(program.render(folder / source, *args)), f"{output}: the pages differ from the command line")
    expect(program.leftovers() == [], f"files are left: {program.leftovers()}")


@test
def program_and_mcp_have_the_same_version(program):
    result = program.run("--version")
    expect(result.returncode == 0 and re.fullmatch(r"druckreif \S+\n", result.stdout), f"the version is {result.stdout!r}")
    with LocalMCP(program, program.folder) as client:
        expect(client.info["serverInfo"]["version"] == result.stdout.split()[1], f"server is {client.info}")


@test
def local_mcp_replaces_only_on_request(program):
    folder = program.folder / "documents"
    folder.mkdir()
    (folder / "a.md").write_text("# Text")
    (folder / "a.pdf").write_text("old")
    with LocalMCP(program, folder) as client:
        expect_tool_error(client.tool("render_document", path="a.md"), "already exists")
        expect((folder / "a.pdf").read_text() == "old", "the PDF was replaced")
        expect(not client.tool("render_document", path="a.md", replace=True).get("isError"), "replace does not work")
        expect((folder / "a.pdf").read_bytes().startswith(b"%PDF"), "the PDF was not replaced")


@test
def local_mcp_stays_in_its_folder(program):
    outside, folder = program.folder / "outside", program.folder / "documents"
    outside.mkdir()
    folder.mkdir()
    (outside / "secret.md").write_text("# Secret")
    shutil.copy(DOCUMENTS / "themes/valid-a5.json", outside / "theme.json")
    (folder / "a.md").write_text("# Text")
    (folder / "link.md").symlink_to(outside / "secret.md")
    (folder / "folder-link").symlink_to(outside, target_is_directory=True)
    (folder / "link.pdf").symlink_to(outside / "victim.pdf")
    (outside / "victim.pdf").write_text("old")
    with LocalMCP(program, folder) as client:
        for arguments, text in [
            ({"path": "../outside/secret.md"}, "not found in"),
            ({"path": str(outside / "secret.md")}, "not found in"),
            ({"path": str(outside / "missing.md")}, "not found in"),
            ({"path": "link.md"}, "not found in"),
            ({"path": "folder-link/secret.md"}, "not found in"),
            ({"path": "a.md", "output": "../outside/a.pdf"}, "not found in"),
            ({"path": "a.md", "output": "folder-link/a.pdf"}, "not found in"),
            ({"path": "a.md", "theme": "../outside/theme.json"}, "not found in"),
            ({"path": "a.md", "output": "a.md", "replace": True}, "must end with .pdf"),
            ({"markdown": "# x"}, "needs output"),
            ({"path": "a.md", "backend": "latex"}, "LaTeX is not"),
            ({"path": r"\\127.0.0.1\share\secret.md"}, "not found in"),
            ({}, "either path or markdown"),
            ({"path": "a.md", "markdown": "# x"}, "either path or markdown"),
            ({"markdown": "![x](a.png)", "output": "x.pdf"}, "exit code 3"),
        ]:
            expect_tool_error(client.tool("render_document", **arguments), text)
        client.tool("render_document", path="a.md", output="link.pdf", replace=True)
        expect((outside / "victim.pdf").read_text() == "old", "a link led to a file outside the folder")
        expect(sorted(file.name for file in outside.iterdir()) == ["secret.md", "theme.json", "victim.pdf"], "a file was written outside the folder")
    expect(program.run("mcp", "--folder", str(folder / "missing")).returncode == 2, "a missing folder is accepted")
    expect(program.run("mcp", "file.md").returncode == 2, "an argument is accepted")


def run_test(command, function):
    with tempfile.TemporaryDirectory() as folder:
        try:
            function(Program(command, Path(folder).resolve()))
        except Exception as error:
            return function.__name__, f"{type(error).__name__}: {error}"
    return function.__name__, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--filter", default="")
    options = parser.parse_args()
    command = shlex.split(options.command)
    if Path(command[0]).exists():
        command[0] = str(Path(command[0]).absolute())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda function: run_test(command, function), [t for t in TESTS if options.filter in t.__name__]))
    failures = [(name, problem) for name, problem in results if problem]
    for name, problem in failures:
        print("FAIL", name, problem, sep="\n     ")
    print(f"{len(results) - len(failures)} of {len(results)} passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
