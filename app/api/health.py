"""Health check endpoint for container orchestration probes.

Liveness: is the process alive?
Readiness: can the service handle requests? (checks DB connectivity)
"""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Liveness probe — returns 200 if the process is running."""
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(session: AsyncSession = Depends(get_session)):
    """Readiness probe — verifies database connectivity."""
    await session.execute(text("SELECT 1"))
    return {"status": "ready"}
