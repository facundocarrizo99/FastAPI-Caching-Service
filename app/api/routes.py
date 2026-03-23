"""API route definitions.

Thin controller layer — validates input, delegates to domain service,
formats output. No business logic here.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import PayloadCreateResponse, PayloadReadResponse, PayloadRequest
from app.domain.service import create_payload, get_payload
from app.infrastructure.database import get_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/payload", response_model=PayloadCreateResponse, status_code=201)
async def create_payload_endpoint(
    request: PayloadRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create a new payload from two input lists.

    Returns 201 with the payload ID and interleaved result.
    Idempotent: identical inputs always return the same payload ID.
    """
    payload_id, result = await create_payload(session, request.list_1, request.list_2)
    return PayloadCreateResponse(id=payload_id, result=result)


@router.get("/payload/{payload_id}", response_model=PayloadReadResponse)
async def read_payload_endpoint(
    payload_id: int,
    session: AsyncSession = Depends(get_session),
):
    """Retrieve a previously created payload by ID."""
    payload = await get_payload(session, payload_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="Payload not found")
    return PayloadReadResponse(**payload)
