# Server

**Use this** to create PDFs from another program over HTTP, or to run one druckreif for a team. The same server also offers [hosted MCP](ai-assistants.md#hosted).

| Your situation | Use |
|---|---|
| Only programs on this computer, for trying it out | [Without Docker](#without-docker) |
| Anything that runs permanently | [With Docker](#with-docker) |
| Other computers should reach it | With Docker, then [open it to others](#open-it-to-others) |

## Without Docker

Install the [command line](command-line.md) first. No token is needed, because only this computer can reach the server.

```bash
druckreif serve
curl -F document=@notes.md http://127.0.0.1:8080/v1/render --fail-with-body -o notes.pdf    # in a second terminal
```

## With Docker

Do the [Docker setup](docker.md#setup) first. Then, in the project folder:

```bash
export DRUCKREIF_TOKEN=$(openssl rand -hex 32)    # the access token, keep it secret
docker compose --file docker/compose.yaml up --detach
curl -H "Authorization: Bearer $DRUCKREIF_TOKEN" -F document=@notes.md http://127.0.0.1:8080/v1/render --fail-with-body -o notes.pdf
```

Stop it with `docker compose --file docker/compose.yaml down`.

## Open it to others

druckreif has no HTTPS of its own. Put a web server with HTTPS in front, on the same computer. With [Caddy](https://caddyserver.com), the whole configuration is:

```text
print.example.org {
    reverse_proxy 127.0.0.1:8080
}
```

Then tell druckreif about it and start it again:

```bash
export DRUCKREIF_PUBLIC_URL=https://print.example.org    # download links start with this address
export DRUCKREIF_TRUST_PROXY=true                        # limits every client separately, not all together
docker compose --file docker/compose.yaml up --detach
```

Before you do this, know the limits:

- **One token for everyone.** You cannot block a single person. That is fine for you or a small team, not for a public service.
- **Outgoing connections are not blocked.** druckreif never needs any. Block them in your firewall, so that a break-in could not send data out.
- **Updates are your job.** Watch the [releases](https://github.com/johannesheinz/druckreif/releases), download the new image and start the server again.

## Settings

| Docker | Without Docker | Meaning |
|---|---|---|
| `DRUCKREIF_TOKEN` | the same variable | Access token, at least 16 characters. Required if other computers can reach the server |
| `DRUCKREIF_PORT` | `--listen HOST:PORT` | Default: port 8080, only on this computer |
| `DRUCKREIF_PUBLIC_URL` | `--public-url URL` | Address for download links |
| `DRUCKREIF_TRUST_PROXY=true` | `--trust-proxy` | Only behind a proxy that sets `X-Forwarded-For` |
| `DRUCKREIF_RATE_LIMIT` | `--rate-limit N` | Requests per minute and client. Default: 60 with a token, no limit without. 0 turns it off |
| | `--parallel N` | Documents rendered at the same time. Default: 1, and 4 more may wait |
| | `--keep-seconds N` | How long links and uploads last. Default: 900 |
| | `--allow-latex` | Only for documents you trust, see [LaTeX](command-line.md#latex) |

## Requests

| Request | Purpose |
|---|---|
| `POST /v1/render` | Send a document, get the PDF |
| `GET /v1/themes` | List the themes |
| `POST /v1/documents` | Upload a ZIP for the hosted MCP server, get a `documentId` |
| `GET /health` | Check that the server runs. Needs no token |

`/v1/render` takes a form with `document` and, if you like, `theme` or `themeFile`, `title`, `author`, `date`, `lang` and `toc`. Uploads and PDFs are deleted right after the answer.

**Try them in [Bruno](https://www.usebruno.com):** open the folder `bruno/` as a collection, copy `bruno/.env.example` to `bruno/.env`, enter your address and token, and choose the environment `local` or `hosted`.

## Common problems

| Answer | Meaning |
|---|---|
| 401 | The token is missing or wrong |
| 403 | Without a token, the server only answers requests to `127.0.0.1` or `localhost` |
| 422 | The document or theme has a problem. The message says which |
| 429 | Too many requests. `Retry-After` says how many seconds to wait |
| 503 | Too many documents at once, or the storage is full. Try again later |

All rules are in the [specification](specification.md#http-api).
