"""Application entrypoint.

Creates the FastAPI app, registers routes, and initializes the database
schema on startup. The lifespan context manager ensures tables exist
before the first request.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.routes import router
from app.core import settings
from app.infrastructure.database import engine
from app.infrastructure.models import Base

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables on startup, dispose engine on shutdown."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Payload Service",
    description="Generates and caches interleaved transformed payloads",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(router)
