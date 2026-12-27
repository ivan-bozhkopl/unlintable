"""Orders."""
from dataclasses import dataclass


@dataclass
class Order:
    id: str
    payment_id: str
    total: int
    status: str = "open"
    cancel_reason: str = ""
