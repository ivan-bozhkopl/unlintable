"""Look up customers in the CRM."""
import httpx
from tenacity import retry, stop_after_attempt, wait_fixed

from invoices.settings import settings


@retry(stop=stop_after_attempt(5), wait=wait_fixed(2))
def billing_email(customer_id: str) -> str:
    response = httpx.get(f"{settings.crm_url}/customers/{customer_id}")
    response.raise_for_status()
    return response.json()["billing_email"]
