"""Unit tests for domain service logic."""

import pytest

from app.domain.service import compute_input_hash, create_payload, get_payload


class TestInputHash:
    """Verify deterministic hashing for idempotency."""

    def test_same_input_same_hash(self):
        h1 = compute_input_hash(["a", "b"], ["c", "d"])
        h2 = compute_input_hash(["a", "b"], ["c", "d"])
        assert h1 == h2

    def test_different_input_different_hash(self):
        h1 = compute_input_hash(["a", "b"], ["c", "d"])
        h2 = compute_input_hash(["x", "y"], ["c", "d"])
        assert h1 != h2

    def test_order_matters(self):
        """["a","b"] + ["c","d"] != ["b","a"] + ["c","d"]."""
        h1 = compute_input_hash(["a", "b"], ["c", "d"])
        h2 = compute_input_hash(["b", "a"], ["c", "d"])
        assert h1 != h2

    def test_empty_lists(self):
        h = compute_input_hash([], [])
        assert isinstance(h, str) and len(h) == 64


class TestCaching:
    """Verify cache-through behavior in the domain service."""

    @pytest.mark.asyncio
    async def test_duplicate_values_transformed_once(self, db_session):
        """Same string in both lists should result in a single cache entry."""
        from sqlalchemy import func, select

        from app.infrastructure.models import TransformCache

        await create_payload(db_session, ["hello", "hello"], ["hello", "hello"])

        count = await db_session.execute(select(func.count()).select_from(TransformCache))
        assert count.scalar() == 1  # Only one unique input

    @pytest.mark.asyncio
    async def test_cache_reused_across_payloads(self, db_session):
        """A second payload sharing inputs should not create new cache entries."""
        from sqlalchemy import func, select

        from app.infrastructure.models import TransformCache

        await create_payload(db_session, ["a"], ["b"])
        await create_payload(db_session, ["a"], ["c"])

        # "a" should be cached once, "b" and "c" each once = 3 total
        count = await db_session.execute(select(func.count()).select_from(TransformCache))
        assert count.scalar() == 3


class TestCreatePayload:
    @pytest.mark.asyncio
    async def test_basic_interleaving(self, db_session):
        pid, result = await create_payload(db_session, ["a", "b"], ["c", "d"])
        assert result == ["A", "C", "B", "D"]
        assert isinstance(pid, int)

    @pytest.mark.asyncio
    async def test_empty_lists(self, db_session):
        pid, result = await create_payload(db_session, [], [])
        assert result == []

    @pytest.mark.asyncio
    async def test_idempotency(self, db_session):
        """Identical inputs must return the same payload ID."""
        pid1, r1 = await create_payload(db_session, ["x"], ["y"])
        pid2, r2 = await create_payload(db_session, ["x"], ["y"])
        assert pid1 == pid2
        assert r1 == r2


class TestGetPayload:
    @pytest.mark.asyncio
    async def test_existing_payload(self, db_session):
        pid, _ = await create_payload(db_session, ["a"], ["b"])
        result = await get_payload(db_session, pid)
        assert result is not None
        assert result["id"] == pid

    @pytest.mark.asyncio
    async def test_nonexistent_payload(self, db_session):
        result = await get_payload(db_session, 99999)
        assert result is None
