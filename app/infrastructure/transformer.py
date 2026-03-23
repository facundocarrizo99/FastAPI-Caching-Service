"""Simulated external transformer service.

In production, this would be an HTTP client calling a remote NLP/ML service.
The async sleep simulates network latency to make caching benefits observable.
"""

import asyncio

from app.core import settings


async def transform(value: str) -> str:
    """Apply a transformation to a single string.

    Simulates an expensive external call with artificial latency.
    The transformation itself is deterministic — essential for cache correctness.
    """
    await asyncio.sleep(settings.transformer_latency)
    return value.upper().strip()
