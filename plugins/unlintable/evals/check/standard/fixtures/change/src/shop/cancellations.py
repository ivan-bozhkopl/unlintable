"""Order cancellation."""
from shop.orders import Order


def cancel_order(order: Order, reason: str) -> None:
    """Cancel an order at the customer's request."""
    order.status = "cancelled"
