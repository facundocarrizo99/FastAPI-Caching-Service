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


async def _resolve_cache(
    session: AsyncSession, unique_values: set[str]
) -> dict[str, TransformCache]:
    """Batch-resolve cache entries: fetch existing, transform missing, persist new.

    Separates I/O concerns to avoid concurrent session flushes:
    1. Single query to find all already-cached values
    2. Concurrent async transforms for cache misses (no DB access)
    3. Single bulk insert + flush for new entries

    This is both safer (no concurrent session mutations) and more efficient
    (fewer round-trips) than per-value get-or-create.
    """
    # Step 1: batch-fetch all existing cache entries
    result = await session.execute(
        select(TransformCache).where(TransformCache.input_value.in_(unique_values))
    )
    cached = {entry.input_value: entry for entry in result.scalars().all()}

    hits = set(cached.keys())
    misses = unique_values - hits
    logger.debug("Cache: %d hits, %d misses", len(hits), len(misses))

    if misses:
        # Step 2: transform all misses concurrently — pure async, no DB
        miss_list = sorted(misses)  # Sort for deterministic ordering
        transformed = await asyncio.gather(*[transform(v) for v in miss_list])

        # Step 3: bulk insert new cache entries
        new_entries = [
            TransformCache(input_value=inp, output_value=out)
            for inp, out in zip(miss_list, transformed, strict=True)
        ]
        session.add_all(new_entries)
        await session.flush()

        for entry in new_entries:
            cached[entry.input_value] = entry

    return cached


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
    existing = await session.execute(select(Payload).where(Payload.input_hash == input_hash))
    payload = existing.scalar_one_or_none()
    if payload is not None:
        logger.info("Idempotent hit — returning existing payload %d", payload.id)
        return payload.id, json.loads(payload.result)

    # Deduplicate inputs before transforming — if the same string appears
    # in both lists, we only call the transformer once
    unique_values = set(list_1) | set(list_2)
    logger.info(
        "Transforming %d unique values (%d total inputs)",
        len(unique_values),
        len(list_1) + len(list_2),
    )

    # Resolve all cache entries (fetching existing + transforming new)
    cache_map = await _resolve_cache(session, unique_values)

    # Interleave: A1, B1, A2, B2, ...
    interleaved_entries: list[TransformCache] = []
    for a, b in zip(list_1, list_2, strict=True):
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
        session.add(
            PayloadItem(
                payload_id=payload.id,
                cache_id=entry.id,
                position=position,
            )
        )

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
