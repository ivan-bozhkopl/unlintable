"""Refunds support offers as an apology."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_apology(order: Order, amount: int, agent: str) -> None:
    """Refund the amount the agent offers as an apology."""
    gateway.refund(order.payment_id, amount)
    audit.record("apology", order.id, amount=amount)
