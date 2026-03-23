"""Core business logic for payload creation and retrieval.

This is the domain layer — it orchestrates caching, transformation, and
persistence without knowing about HTTP or FastAPI. All I/O is injected
via the session parameter.
"""

import asyncio
import hashlib
import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import Payload, PayloadItem, TransformCache
from app.infrastructure.transformer import transform

logger = logging.getLogger(__name__)


def compute_input_hash(list_1: list[str], list_2: list[str]) -> str:
    """Deterministic hash for idempotency.

    Uses JSON serialization of both lists to produce a stable SHA-256 digest.
    This means ["a","b"] + ["c","d"] always maps to the same payload ID,
    regardless of when or how many times it's submitted.
    """
    canonical = json.dumps({"list_1": list_1, "list_2": list_2}, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def _get_or_transform(session: AsyncSession, value: str) -> TransformCache:
    """Look up a cached transform result, or compute and cache it.

    Cache key strategy: the raw input string itself. This is correct because
    the transformer is deterministic — same input always yields same output.
    """
    cached = await session.execute(
        select(TransformCache).where(TransformCache.input_value == value)
    )
    entry = cached.scalar_one_or_none()
    if entry is not None:
        logger.debug("Cache HIT for '%s'", value)
        return entry

    logger.debug("Cache MISS for '%s' — calling transformer", value)
    result = await transform(value)
    entry = TransformCache(input_value=value, output_value=result)
    session.add(entry)
    # Flush to get the ID assigned, but don't commit yet —
    # the caller controls the transaction boundary
    await session.flush()
    return entry


async def create_payload(
    session: AsyncSession, list_1: list[str], list_2: list[str]
) -> tuple[int, list[str]]:
    """Create (or return existing) payload from two input lists.

    Returns (payload_id, interleaved_result).

    Idempotency: if the same inputs were already processed, returns the
    existing payload without recomputation. The SHA-256 hash of the canonical
    input serves as the idempotency key.
    """
    input_hash = compute_input_hash(list_1, list_2)

    # Check for existing payload (idempotency)
    existing = await session.execute(
        select(Payload).where(Payload.input_hash == input_hash)
    )
    payload = existing.scalar_one_or_none()
    if payload is not None:
        logger.info("Idempotent hit — returning existing payload %d", payload.id)
        return payload.id, json.loads(payload.result)

    # Deduplicate inputs before transforming — if the same string appears
    # in both lists, we only call the transformer once
    unique_values = set(list_1) | set(list_2)
    logger.info("Transforming %d unique values (%d total inputs)", len(unique_values), len(list_1) + len(list_2))

    # Batch transform: run all unique values concurrently for maximum throughput
    cache_tasks = [_get_or_transform(session, v) for v in unique_values]
    await asyncio.gather(*cache_tasks)

    # Now all values are cached — build the interleaved result
    # Re-fetch from cache to get the entries in the order we need
    cache_map: dict[str, TransformCache] = {}
    for v in unique_values:
        result = await session.execute(
            select(TransformCache).where(TransformCache.input_value == v)
        )
        cache_map[v] = result.scalar_one()

    # Interleave: A1, B1, A2, B2, ...
    interleaved_entries: list[TransformCache] = []
    for a, b in zip(list_1, list_2):
        interleaved_entries.append(cache_map[a])
        interleaved_entries.append(cache_map[b])

    interleaved_values = [e.output_value for e in interleaved_entries]

    # Persist the payload
    payload = Payload(
        input_hash=input_hash,
        result=json.dumps(interleaved_values),
    )
    session.add(payload)
    await session.flush()

    # Persist ordered references for relational integrity
    for position, entry in enumerate(interleaved_entries):
        session.add(PayloadItem(
            payload_id=payload.id,
            cache_id=entry.id,
            position=position,
        ))

    await session.commit()
    logger.info("Created payload %d with %d items", payload.id, len(interleaved_values))
    return payload.id, interleaved_values


async def get_payload(session: AsyncSession, payload_id: int) -> dict | None:
    """Retrieve a payload by ID. Returns None if not found."""
    result = await session.execute(select(Payload).where(Payload.id == payload_id))
    payload = result.scalar_one_or_none()
    if payload is None:
        return None
    return {
        "id": payload.id,
        "result": json.loads(payload.result),
    }
