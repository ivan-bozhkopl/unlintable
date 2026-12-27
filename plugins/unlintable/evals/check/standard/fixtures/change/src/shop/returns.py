"""Refunds for returned items."""
from shop.orders import Order
from shop.services import audit, gateway


def refund_return(order: Order, amount: int, agent: str) -> None:
    """Refund the amount the agent agreed with the customer."""
    gateway.refund(order.payment_id, amount)
    audit.record("return", order.id, amount=amount)
