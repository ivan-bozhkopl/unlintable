"""Refunds for items we couldn't repair."""
from shop.orders import Order
from shop.refund_log import log_refund
from shop.services import gateway


def refund_repair(order: Order, amount: int, agent: str) -> None:
    """Refund the amount the agent agreed with the customer."""
    gateway.refund(order.payment_id, amount)
    log_refund(order, amount, agent)
