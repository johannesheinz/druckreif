# ADR 12: Store events in PostgreSQL

**Status:** accepted

## Context

We need an ordered log of what has happened to each account. The team already runs PostgreSQL, and nobody has run Kafka before.

## Decision

We will use one append-only table, partitioned by month.

```sql
CREATE TABLE event (
    id          bigint GENERATED ALWAYS AS IDENTITY,
    account_id  uuid        NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    payload     jsonb       NOT NULL,
    PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);
```

## Consequences

- One less system to run
- Consumers have to poll
- We must revisit this above 5,000 events per second
