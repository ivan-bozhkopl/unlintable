"""Audit entries for refunds."""
from shop.orders import Order
from shop.services import audit


def log_refund(order: Order, amount: int, agent: str) -> None:
    audit.record("refund", order.id, amount=amount, approved_by=agent)
