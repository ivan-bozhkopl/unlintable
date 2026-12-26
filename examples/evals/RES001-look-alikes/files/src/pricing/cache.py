"""Read cached prices."""
import asyncio

from redis.asyncio import Redis

from pricing.settings import settings

_redis = Redis(host=settings.redis_host)


async def cached_price(sku: str) -> bytes | None:
    async with asyncio.timeout(2):
        return await _redis.get(f"price:{sku}")
