# tidepool

<!-- badges are removed for print -->

A small command-line tool that keeps **local caches** in sync with a remote store.

- Fast: only changed blocks are sent
- Safe: every write is atomic
- Small: one binary, no daemon

## Installation

```bash
git clone https://example.org/tidepool.git
cd tidepool && make install PREFIX="$HOME/.local"
```

## Usage

```console
$ tidepool sync ./cache s3://bucket/cache --dry-run
would upload 3 blocks (1.2 MiB)
```

| Flag | Meaning |
|------|---------|
| `--dry-run` | Show what would change |
| `--jobs N` | Number of parallel uploads |

See [the documentation](https://example.org/docs) or [CONTRIBUTING](CONTRIBUTING.md).

## License

MIT
