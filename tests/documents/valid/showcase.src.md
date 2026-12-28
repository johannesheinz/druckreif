---
title: "Widget Service Handbook"
subtitle: "Operations & design"
author: [Ada Example, Bo Sample]
date: 2026-12-28
---

# Overview

The widget service stores the state of each widget and sends an event when that state has changed. This is the text that we use to check how a paragraph looks when it runs over more than one line, with *emphasis*, **strong text**, `inline_code()` and a [link](https://example.org).[^1] It also has ~~removed~~ text and "quotes" -- all of them common.

A second paragraph follows, so that the indentation or the spacing between them is visible in both of the backends and for all of the themes.

[^1]: A footnote with `code` in it.

## Configuration

| Variable | Type | Default | Description |
|:---|:---|---:|:---|
| `WIDGET_DATABASE_URL` | string | – | Connection string for the PostgreSQL database that holds the widgets |
| `WIDGET_MAX_CONNECTIONS` | integer | 20 | Upper limit for open connections, shared by all of the workers in one process |
| `WIDGET_LOG_LEVEL` | enum | info | One of debug, info, warn, error |

```go
// Serve starts the HTTP server and blocks until the context is cancelled.
func Serve(ctx context.Context, addr string, handler http.Handler, logger *slog.Logger, timeout time.Duration) error {
	server := &http.Server{Addr: addr, Handler: handler}
	go func() { <-ctx.Done(); server.Shutdown(context.Background()) }()
	return server.ListenAndServe()
}
```

```
plain block → no language
├── a_b
└── c
```

> [!WARNING]
> Do not run this **twice**.
>
> - It drops the table
> - It cannot be undone

### Checklist

- [x] Done
- [ ] Open
  1. Nested
  2. Items

> A block quote that is long enough to run over the end of the line, so that the indentation can be seen on both sides.

Inline math $O(n \log n)$ and a display:

$$\sum_{i=1}^{n} \frac{1}{i^2} \le \frac{\pi^2}{6}, \quad A = \begin{pmatrix} a & b \\ c & d \end{pmatrix}$$

| Code | Meaning |
|---|---|
| 0 | OK → fine ✓ |
| 1 | Error |

![System overview](images/flow.png){width=70%}
