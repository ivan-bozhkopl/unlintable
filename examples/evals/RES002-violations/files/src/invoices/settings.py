from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    accounting_url: str = "https://accounting.example.com/invoices"
    crm_url: str = "https://crm.example.com"
    vat_url: str = "https://vat.example.com/numbers"
    http_timeout_seconds: float = 10.0
    max_attempts: int = 4


settings = Settings()
