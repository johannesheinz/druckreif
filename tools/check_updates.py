"""Compares the pinned programs with their latest stable releases on GitHub: python3 tools/check_updates.py

Dependabot updates the Go modules, base images and GitHub actions, but it does not know these programs.
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def latest_version(repository):
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"https://api.github.com/repos/{repository}/releases/latest", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return re.search(r"\d+(\.\d+)+", json.load(response)["tag_name"])[0]


def main():
    outdated = False
    for tools in ("docker/tools.json", "tests/tools.json"):
        for tool in json.loads((ROOT / tools).read_text(encoding="utf-8")):
            name, pinned = tool["name"].rsplit(" ", 1)
            repository = re.match(r"https://github\.com/([^/]+/[^/]+)/", tool["archives"]["amd64"]["url"])[1]
            latest = latest_version(repository)
            print(f"{'ok      ' if latest == pinned else 'outdated'} {name} {pinned}, latest {latest}")
            outdated |= latest != pinned
    sys.exit(1 if outdated else 0)


if __name__ == "__main__":
    main()
