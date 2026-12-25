"""Client for the supplier API."""
import requests

from pricing.settings import settings


class SupplierClient:
    def __init__(self, base_url: str) -> None:
        self._base_url = base_url
        self._session = requests.Session()

    def get(self, path: str) -> requests.Response:
        return self._session.get(f"{self._base_url}{path}", timeout=settings.supplier_timeout_seconds)


supplier_client = SupplierClient(settings.supplier_url)
