"""Read stock levels from the warehouse."""
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from imports.metrics import count_retry


@retry(
    retry=retry_if_exception_type((httpx.ConnectError, httpx.ReadTimeout)),
    stop=stop_after_attempt(60),
    wait=wait_fixed(1),
    before_sleep=count_retry,
)
def stock_level(sku: str) -> int:
    response = httpx.get(f"https://warehouse.example.com/stock/{sku}")
    response.raise_for_status()
    return response.json()["quantity"]
