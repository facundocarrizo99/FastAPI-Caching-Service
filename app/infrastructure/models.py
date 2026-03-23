"""SQLAlchemy ORM models.

Schema design decisions:
- TransformCache: keyed by raw input string for O(1) cache lookups.
  Index on `input_value` ensures fast existence checks before calling
  the (expensive) external transformer.
- Payload: stores the final interleaved result as JSON. The `input_hash`
  column enables idempotency — identical inputs always map to the same
  payload ID without recomputation.
- PayloadItem: normalized join table linking payloads to their ordered
  transformed values. Enables future queries like "which payloads used
  this transformed value?" without parsing JSON.
"""

from sqlalchemy import Column, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class TransformCache(Base):
    """Cache for transformer function results.

    One row per unique input string. Shared across all payloads —
    if two requests contain the same string, it's transformed once.
    """

    __tablename__ = "transform_cache"

    id = Column(Integer, primary_key=True)
    input_value = Column(String, nullable=False, unique=True, index=True)
    output_value = Column(String, nullable=False)


class Payload(Base):
    """A generated payload with its interleaved result.

    input_hash: SHA-256 of the canonical input representation.
    Serves as the idempotency key — same input always yields same payload.
    """

    __tablename__ = "payloads"

    id = Column(Integer, primary_key=True)
    input_hash = Column(String(64), nullable=False, unique=True, index=True)
    result = Column(Text, nullable=False)  # JSON-serialized interleaved list

    items = relationship("PayloadItem", back_populates="payload", order_by="PayloadItem.position")


class PayloadItem(Base):
    """Ordered reference from a payload to a cached transform result.

    Preserves the interleaved ordering and enables relational queries
    without JSON parsing.
    """

    __tablename__ = "payload_items"

    id = Column(Integer, primary_key=True)
    payload_id = Column(Integer, ForeignKey("payloads.id"), nullable=False)
    cache_id = Column(Integer, ForeignKey("transform_cache.id"), nullable=False)
    position = Column(Integer, nullable=False)

    payload = relationship("Payload", back_populates="items")
    cache_entry = relationship("TransformCache")


# Composite index for efficient lookup of items by payload in order
Index("ix_payload_items_payload_position", PayloadItem.payload_id, PayloadItem.position)
