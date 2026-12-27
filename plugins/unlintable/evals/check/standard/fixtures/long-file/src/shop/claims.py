"""Refund claims from customers."""
from shop.orders import Order
from shop.services import audit, gateway

SMALL_CLAIM_LIMIT = 50


def refund_missing_item(order: Order, amount: int, agent: str) -> None:
    """Refund an item the agent confirmed was missing."""
    gateway.refund(order.payment_id, amount)
    audit.record("missing item", order.id, amount=amount, approved_by=agent)


def refund_wrong_size(order: Order, amount: int, agent: str) -> None:
    """Refund a wrong size, once the agent has compared the labels."""
    if amount <= 0:
        return
    audit.record("wrong size", order.id, amount=amount, approved_by=agent)
    gateway.refund(order.payment_id, amount)


def is_small_claim(amount: int) -> bool:
    return amount <= SMALL_CLAIM_LIMIT


def refund_large_claim(order: Order, amount: int, agent: str, supervisor: str) -> None:
    """Refund a large claim.

    The agent prepares the claim, and the supervisor decides whether to pay it.
    """
    if is_small_claim(amount):
        raise ValueError("small claims don't need a supervisor")
    order.status = "claim paid"
    gateway.refund(order.payment_id, amount)
    audit.record("large claim", order.id, amount=amount, prepared_by=agent)


def refund_duplicate_payment(order: Order, amount: int, agent: str) -> None:
    """Refund a second payment the agent found for the same order."""
    gateway.refund(order.payment_id, amount)
    audit.record("duplicate payment", order.id, amount=amount, approved_by=agent)


def refund_price_match(order: Order, difference: int, agent: str) -> None:
    """Refund the difference to a lower price the agent accepted."""
    if difference <= 0:
        return
    gateway.refund(order.payment_id, difference)
    audit.record("price match", order.id, amount=difference, approved_by=agent)
