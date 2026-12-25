---
id: ORD002
title: Customer emails name the order
source: Orders team agreement, 2026-02
severity: low
applies_when: >
  Python code sends an email to a customer.
status: active
---

## Rule

Every email to a customer about an order names the order number in its subject.

## Why

Support finds the order from the subject line when the customer replies.

## Violation

An email about one order whose subject doesn't contain the order number.

## Not a violation

- An email that isn't about one order, such as a newsletter.

## Examples

Bad:

```python
mailer.send(customer.email, subject="Your order has shipped")
```

Fixed:

```python
mailer.send(customer.email, subject=f"Order {order.id} has shipped")
```

Looks bad, but is fine (not about one order):

```python
mailer.send(customer.email, subject="Our spring collection")
```
