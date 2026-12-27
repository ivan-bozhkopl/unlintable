"""Price differences on exchanged items."""
from shop.orders import Order
from shop.services import audit, gateway


def _log_decision(order: Order, amount: int, agent: str) -> None:
    audit.record("exchange", order.id, amount=amount, approved_by=agent)


def refund_difference(order: Order, new_total: int, agent: str) -> None:
    """Refund the difference the agent agreed for a cheaper item."""
    amount = order.total - new_total
    if amount <= 0:
        return
    _log_decision(order, amount, agent)
    gateway.refund(order.payment_id, amount)


def refund_delivery(order: Order, fee: int, agent: str) -> None:
    """Refund the delivery fee when the agent decides the exchange was our mistake."""
    gateway.refund(order.payment_id, fee)
    audit.record("delivery fee", order.id, amount=fee)
