---
title: "Runbook: queue backlog"
author: Platform Team
---

# When to use this

Use this when the alert `QueueBacklogHigh` has fired for more than 10 minutes.

> [!CAUTION]
> Do not purge the queue. The messages cannot be restored.

# Steps

1. Check the consumer.

   ```bash
   kubectl -n prod get pods -l app=consumer -o wide
   ```

2. Look for a stuck message.
   - The same ID appears in every log line
   - The retry count keeps growing
3. Scale up, then wait five minutes.

   ```bash
   kubectl -n prod scale deploy/consumer --replicas=8
   ```

# Checklist

- [x] Alert acknowledged
- [ ] Backlog below 1,000
- [ ] Replicas back to 3
