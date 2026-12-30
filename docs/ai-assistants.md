# AI assistants (MCP)

**Use this** to let an assistant such as Claude Code create PDFs for you. MCP is the protocol that assistants use to call other programs.

| Your situation | Use |
|---|---|
| The assistant runs on your computer | [Local](#local), recommended |
| The assistant runs somewhere else, or a team shares one server | [Hosted](#hosted) |

## Local

The assistant can read and write files in **one folder** that you choose.

**Setup:** install the [command line](command-line.md) first. Then, in the same terminal:

```bash
claude mcp add druckreif -- "$(command -v druckreif)" mcp --folder "$HOME/Documents"
```

On Windows, write the full path instead, such as `C:\Tools\druckreif\druckreif.exe`.

With [Docker](docker.md) instead, the folder is the one in which the assistant starts:

```bash
claude mcp add druckreif --env DRUCKREIF_IMAGE=ghcr.io/johannesheinz/druckreif -- "$(command -v druckreif)" mcp
```

**Example:** ask "Render notes.md as a PDF with the technical theme."

An existing PDF is only replaced if you ask for it. LaTeX is off. `--allow-latex` turns it on, but only do that if the assistant never renders documents or images from other people.

## Hosted

The assistant sends the text to a server and gets a **download link** back. It cannot see any files on the server.

**Setup:** start a [server](server.md) with an access token. Then:

```bash
claude mcp add --transport http druckreif-server http://127.0.0.1:8080/mcp --header "Authorization: Bearer $DRUCKREIF_TOKEN"
```

**Example:** ask "Render this summary as a PDF and protect the link with a password."

- The link works for 15 minutes. Then the PDF is deleted.
- Anyone with the link can open the PDF, unless it has a password. The browser asks for a user name too; any name works.
- After 10 wrong passwords, the PDF is deleted.
- The assistant knows the password, so do not reuse one of yours.
- For documents with images, upload a ZIP first, see [Server](server.md#requests).

## Common problems

| Problem | What to do |
|---|---|
| `not found in ...` | The file must be inside the folder of the local server |
| The link does not open for others | Set the public address of the server, see [Server](server.md#open-it-to-others) |
| The assistant does not see the tools | Check the connection with `claude mcp list` |
