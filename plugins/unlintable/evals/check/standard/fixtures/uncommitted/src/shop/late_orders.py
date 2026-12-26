"""Refunds for late orders."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_late_order(order: Order, amount: int, agent: str) -> None:
    """Refund the amount the agent offers for a late order."""
    gateway.refund(order.payment_id, amount)
    audit.record("late order", order.id, amount=amount)
