"""Orders the carrier lost."""
from shop.orders import Order
from shop.services import audit, gateway


def on_carrier_report(order: Order, delivered: bool) -> None:
    """Handle the carrier's daily delivery report."""
    if delivered:
        order.status = "delivered"
        return
    order.status = "undelivered"
    gateway.refund(order.payment_id, order.total)
    audit.record("lost parcel", order.id, reason="carrier reported it undelivered")
