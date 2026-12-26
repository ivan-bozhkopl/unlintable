"""Read exchange rates."""
import httpx

from pricing.settings import settings


def latest_rates() -> dict:
    response = httpx.get(settings.rates_url)
    response.raise_for_status()
    return response.json()
