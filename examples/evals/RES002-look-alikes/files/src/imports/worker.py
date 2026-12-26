"""Import products from the queue."""
from collections.abc import Callable
from typing import Protocol

from imports.failures import Failure, classify


class Queue(Protocol):
    def ack(self, message: dict) -> None: ...

    def requeue(self, message: dict) -> None: ...

    def reject(self, message: dict, reason: str) -> None: ...


def handle(queue: Queue, message: dict, import_product: Callable[[dict], None]) -> None:
    try:
        import_product(message)
    except Exception as error:
        if classify(error) is Failure.TRANSIENT:
            queue.requeue(message)
        else:
            queue.reject(message, str(error))
        return
    queue.ack(message)
