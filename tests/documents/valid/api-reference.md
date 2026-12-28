---
title: Orders API
subtitle: Version 2
date: 2026-12-01
toc: true
---

# Authentication

Send a bearer token with each request. A token that has expired returns `401`.

```http
GET /v2/orders?limit=50 HTTP/1.1
Host: api.example.org
Authorization: Bearer <token>
```

# Orders

## `POST /v2/orders`

Creates an order and returns it.

| Field | Type | Required | Notes |
|:--|:--|:-:|:--|
| `customer_id` | string (UUID) | yes | The customer that the order belongs to |
| `lines[].sku` | string | yes | Must exist in the catalogue |
| `lines[].quantity` | integer | yes | From 1 to 999 |
| `note` | string | no | Shown on the invoice, at most 200 characters |

```json
{
  "customer_id": "7b0c2f1e-5a55-4c2f-9d1f-1c9a3c1b7a10",
  "lines": [{ "sku": "PAPER-A4", "quantity": 3 }],
  "note": null
}
```

## Errors

| Status | Code | When |
|--:|:--|:--|
| 400 | `invalid_request` | The body does not match the schema |
| 409 | `duplicate_order` | The idempotency key was used with another body |
| 429 | `rate_limited` | More than 100 requests in 10 seconds |
