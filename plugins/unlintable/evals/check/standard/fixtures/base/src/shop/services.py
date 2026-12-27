"""Payment gateway and audit log used across the shop."""


class Gateway:
    def refund(self, payment_id: str, amount: int) -> None:
        """Send money back to the customer."""


class AuditLog:
    def record(self, event: str, order_id: str, **details: object) -> None:
        """Append one entry to the audit log."""


gateway = Gateway()
audit = AuditLog()
