---
id: ORD005
title: Expired discounts are explained
severity: low
applies_when: >
  Python code rejects a discount code.
status: active
---

## Rule

Code that rejects an expired discount code tells the customer when it expired.

## Why

Customers contact support when a code fails without a reason.

## Violation

Rejecting an expired code with a message that doesn't give the expiry date.

## Not a violation

- A code that never existed: it has no expiry date.

## Examples

Bad:

```python
raise DiscountRejected("invalid code")
```

Fixed:

```python
raise DiscountRejected(f"code expired on {code.expires_on}")
```

Looks bad, but is fine (the code never existed):

```python
raise DiscountRejected("unknown code")
```
