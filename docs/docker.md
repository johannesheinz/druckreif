# Docker

**Use this** to turn files into PDFs without installing Go, Pandoc or Typst. It is also the safest way to render documents from other people. To run a server in Docker, see [Server](server.md).

## Setup

You need Docker. In the project folder:

```bash
make docker                        # builds the image "druckreif" (290 MB)
export PATH="$PWD/docker:$PATH"    # so that "druckreif" works in every folder of this terminal
```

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

**Published image:** instead of `make docker`, you can download the image of a release. `OWNER` is the GitHub account of the project:

```bash
docker pull ghcr.io/OWNER/druckreif:1.0.0
export DRUCKREIF_IMAGE=ghcr.io/OWNER/druckreif:1.0.0    # also used by docker/compose.yaml
```

A plain `docker run --rm -v "$PWD:/work" druckreif notes.md` also works, but without these limits, and on Linux user 65532 must be allowed to write to the folder.

## Common problems

| Problem | What to do |
|---|---|
| A file is not found | It must be in the current folder or below it |
| `was killed, probably because it ran out of memory`, or exit code 137 | Allow more: `DRUCKREIF_MEMORY=1g druckreif notes.md` |
| `No such image` | Run `make docker` in the project folder |
