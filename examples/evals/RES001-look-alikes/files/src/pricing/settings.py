from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    rates_url: str = "https://rates.example.com/latest"
    exports_url: str = "https://exports.example.com"
    export_timeout_seconds: float = 900.0
    redis_host: str = "redis.example.com"
    supplier_url: str = "https://supplier.example.com/v2"
    supplier_timeout_seconds: float = 20.0


settings = Settings()
