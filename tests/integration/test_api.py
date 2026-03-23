"""Integration tests for API endpoints.

Tests the full stack: HTTP → validation → domain → DB → response.
"""

import pytest


class TestCreatePayloadEndpoint:
    @pytest.mark.asyncio
    async def test_create_basic(self, client):
        resp = await client.post(
            "/payload",
            json={
                "list_1": ["hello", "world"],
                "list_2": ["foo", "bar"],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "id" in data
        assert data["result"] == ["HELLO", "FOO", "WORLD", "BAR"]

    @pytest.mark.asyncio
    async def test_create_empty_lists(self, client):
        resp = await client.post(
            "/payload",
            json={
                "list_1": [],
                "list_2": [],
            },
        )
        assert resp.status_code == 201
        assert resp.json()["result"] == []

    @pytest.mark.asyncio
    async def test_unequal_lengths_rejected(self, client):
        resp = await client.post(
            "/payload",
            json={
                "list_1": ["a", "b"],
                "list_2": ["c"],
            },
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_idempotency(self, client):
        """Same input submitted twice must return same payload ID."""
        body = {"list_1": ["x"], "list_2": ["y"]}
        r1 = await client.post("/payload", json=body)
        r2 = await client.post("/payload", json=body)
        assert r1.json()["id"] == r2.json()["id"]

    @pytest.mark.asyncio
    async def test_large_input(self, client):
        """Verify the service handles larger lists without error."""
        n = 500
        body = {
            "list_1": [f"item_{i}" for i in range(n)],
            "list_2": [f"other_{i}" for i in range(n)],
        }
        resp = await client.post("/payload", json=body)
        assert resp.status_code == 201
        assert len(resp.json()["result"]) == n * 2

    @pytest.mark.asyncio
    async def test_missing_field(self, client):
        resp = await client.post("/payload", json={"list_1": ["a"]})
        assert resp.status_code == 422


class TestReadPayloadEndpoint:
    @pytest.mark.asyncio
    async def test_read_existing(self, client):
        create_resp = await client.post(
            "/payload",
            json={
                "list_1": ["a"],
                "list_2": ["b"],
            },
        )
        pid = create_resp.json()["id"]

        read_resp = await client.get(f"/payload/{pid}")
        assert read_resp.status_code == 200
        assert read_resp.json()["result"] == ["A", "B"]

    @pytest.mark.asyncio
    async def test_read_nonexistent(self, client):
        resp = await client.get("/payload/99999")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_read_invalid_id(self, client):
        resp = await client.get("/payload/not-a-number")
        assert resp.status_code == 422
