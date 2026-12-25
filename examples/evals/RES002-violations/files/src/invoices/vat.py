"""Look up VAT numbers."""
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from invoices.settings import settings


class UnknownVatNumber(Exception):
    """The registry has no such number."""


@retry(retry=retry_if_exception_type(UnknownVatNumber), stop=stop_after_attempt(3), wait=wait_exponential())
def company_name(vat_number: str) -> str:
    response = httpx.get(f"{settings.vat_url}/{vat_number}")
    if response.status_code == 404:
        raise UnknownVatNumber(vat_number)
    response.raise_for_status()
    return response.json()["company_name"]
