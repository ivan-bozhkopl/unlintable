---
id: ORD003
title: Cancelled orders keep their reason
source: Orders team agreement, 2026-05
severity: medium
applies_when: >
  Python code cancels an order.
status: draft
---

## Rule

Code that cancels an order stores why in `cancel_reason`.

## Why

The weekly stock review groups cancellations by reason, and a missing one can't be recovered later.

## Violation

Setting an order's status to `"cancelled"` without storing a reason on that order. Report the line that sets the status.

## Not a violation

- A test order, which the stock review ignores.

## Examples

Bad:

```python
order.status = "cancelled"
```

Fixed:

```python
order.status = "cancelled"
order.cancel_reason = "out of stock"
```

Looks bad, but is fine (the stock review ignores test orders):

```python
if order.is_test:
    order.status = "cancelled"
```
