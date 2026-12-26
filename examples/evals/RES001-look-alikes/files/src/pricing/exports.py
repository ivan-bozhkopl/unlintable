"""Download the nightly price export."""
import requests

from pricing.settings import settings


def download_export(name: str) -> bytes:
    response = requests.get(f"{settings.exports_url}/{name}.csv", timeout=settings.export_timeout_seconds)
    response.raise_for_status()
    return response.content
