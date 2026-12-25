"""Upload invoices to the accounting system."""
import time

import requests

from invoices.settings import settings


def upload(invoice: dict) -> dict:
    for attempt in range(settings.max_attempts):
        try:
            response = requests.post(settings.accounting_url, json=invoice, timeout=settings.http_timeout_seconds)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == settings.max_attempts - 1:
                raise
            time.sleep(2**attempt)
    raise AssertionError("unreachable")
