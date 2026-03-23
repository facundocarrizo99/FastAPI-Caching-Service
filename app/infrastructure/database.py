"""Database engine and session management.

Uses SQLAlchemy 2.0 async API with aiosqlite for non-blocking I/O.
SQLite chosen for zero-ops deployment — swap DATABASE_URL for PostgreSQL
in production without changing application code.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core import settings

engine = create_async_engine(
    settings.database_url,
    # SQLite doesn't benefit from connection pooling, but this config
    # works seamlessly if swapped to PostgreSQL
    echo=False,
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncSession:  # type: ignore[misc]
    """Yield a database session for dependency injection."""
    async with async_session_factory() as session:
        yield session
