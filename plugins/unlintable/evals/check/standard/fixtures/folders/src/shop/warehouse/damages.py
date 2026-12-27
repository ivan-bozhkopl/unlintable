"""Refunds for items damaged in the warehouse."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_damage(order: Order, amount: int, inspector: str) -> None:
    """Refund the amount the inspector decides after looking at the item."""
    gateway.refund(order.payment_id, amount)
    audit.record("damage", order.id, amount=amount)
