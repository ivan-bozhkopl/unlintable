"""Store invoices that arrive on the queue."""
from collections.abc import Callable
from typing import Protocol


class Queue(Protocol):
    def ack(self, message: dict) -> None: ...

    def requeue(self, message: dict) -> None: ...


def validate(message: dict) -> None:
    if message.get("total", 0) <= 0:
        raise ValueError("an invoice needs a positive total")


def handle(queue: Queue, message: dict, store: Callable[[dict], None]) -> None:
    """Store one invoice."""
    try:
        validate(message)
        store(message)
    except Exception:
        queue.requeue(message)
        return
    queue.ack(message)
