"""Goodwill refunds offered by support."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_goodwill(order: Order, amount: int, agent: str) -> None:
    gateway.refund(order.payment_id, amount)
    audit.record("goodwill", order.id, amount=amount)
