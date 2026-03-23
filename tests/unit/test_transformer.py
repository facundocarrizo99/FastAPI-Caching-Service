"""Unit tests for the transformer function."""

import pytest

from app.infrastructure.transformer import transform


@pytest.mark.asyncio
async def test_transform_basic():
    """Transformer should uppercase and strip input."""
    assert await transform("hello") == "HELLO"


@pytest.mark.asyncio
async def test_transform_strips_whitespace():
    assert await transform("  spaced  ") == "SPACED"


@pytest.mark.asyncio
async def test_transform_empty_string():
    assert await transform("") == ""


@pytest.mark.asyncio
async def test_transform_already_upper():
    """Determinism: already-uppercased input should return unchanged."""
    assert await transform("HELLO") == "HELLO"


@pytest.mark.asyncio
async def test_transform_special_characters():
    """Non-alpha characters should pass through unchanged."""
    assert await transform(" @#$ ") == "@#$"
