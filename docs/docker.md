# Docker

**Use this** to turn files into PDFs without installing Go, Pandoc or Typst. It is also the safest way to render documents from other people. To run a server in Docker, see [Server](server.md).

## Setup

You need Docker, and this project for its start script:

```bash
git clone https://github.com/johannesheinz/druckreif.git && cd druckreif
docker pull ghcr.io/johannesheinz/druckreif
export DRUCKREIF_IMAGE=ghcr.io/johannesheinz/druckreif
export PATH="$PWD/docker:$PATH"    # so that "druckreif" works in every folder of this terminal
```

- **A fixed version:** add it to both addresses, such as `ghcr.io/johannesheinz/druckreif:1.0.0`.
- **Build it yourself:** run `make docker` instead of the second and third line.

## Example

```bash
cd ~/Documents
druckreif notes.md --theme technical
```

`docker/druckreif` is a small script that starts the container. All options of the [command line](command-line.md) work, except `--backend latex`: LaTeX is not in the image, because one of its libraries has known vulnerabilities.

## What the container can do

- It sees only the current folder and `~/.config/druckreif`.
- It has no network, a read-only file system, no administrator rights and at most 512 MB of memory.
- It runs as your user, so the PDFs belong to you.

A plain `docker run --rm -v "$PWD:/work" ghcr.io/johannesheinz/druckreif notes.md` also works, but without these limits, and on Linux user 65532 must be allowed to write to the folder.

## Common problems

| Problem | What to do |
|---|---|
| A file is not found | It must be in the current folder or below it |
| `was killed, probably because it ran out of memory`, or exit code 137 | Allow more: `DRUCKREIF_MEMORY=1g druckreif notes.md` |
| `No such image` | Set `DRUCKREIF_IMAGE` as in the setup, or run `make docker` in the project folder |
