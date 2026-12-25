---
id: ORD001
title: Refunds record who approved them
source: Orders team agreement, 2026-02
severity: high
applies_when: >
  Python code refunds a customer through the payment gateway.
status: active
---

## Rule

Every refund that a person decides on records who approved it, as `approved_by` in the refund's audit entry.

## Why

Without a named approver, a disputed refund can't be traced to a decision, and finance has to write it off.

## Violation

A call to `gateway.refund(...)` for a refund that a person decided on, where no audit entry for that refund names the approver. Report the line with the `gateway.refund(...)` call.

## Not a violation

- An automatic refund for an order the carrier reported as undelivered: nobody decides on it. Its audit entry gives the reason instead.
- An approver recorded by a helper that the same function calls.

## Examples

Bad:

```python
gateway.refund(order.payment_id, amount)
audit.record("refund", order.id)
```

Fixed:

```python
gateway.refund(order.payment_id, amount)
audit.record("refund", order.id, approved_by=supervisor)
```

Looks bad, but is fine (nobody decides on this refund):

```python
if order.status == "undelivered":
    gateway.refund(order.payment_id, order.total)
    audit.record("refund", order.id, reason="undelivered")
```
