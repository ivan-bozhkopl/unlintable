"""Read supplier stock levels."""
from pricing.supplier import supplier_client


def stock_level(sku: str) -> int:
    response = supplier_client.get(f"/stock/{sku}")
    response.raise_for_status()
    return response.json()["quantity"]
