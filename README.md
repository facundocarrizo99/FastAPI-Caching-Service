# Payload Service

FastAPI microservice that generates and caches interleaved transformed payloads.

## Quick Start

```bash
# With Docker (recommended)
docker compose up --build

# Without Docker
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`. Interactive docs at `/docs`.

## API

```bash
# Create payload
curl -X POST http://localhost:8000/payload \
  -H "Content-Type: application/json" \
  -d '{"list_1": ["hello", "world"], "list_2": ["foo", "bar"]}'
# → {"id": 1, "result": ["HELLO", "FOO", "WORLD", "BAR"]}

# Read payload
curl http://localhost:8000/payload/1
```

## Running Tests

```bash
pip install -e ".[dev]"
pytest -v
```

---

## Assumptions & Clarifications

1. **Transformer is deterministic**: Same input always produces the same output. This is the foundation for caching correctness — if the transformer were non-deterministic, we'd need TTL-based cache invalidation.

2. **"Same input" means exact match**: `["a","b"] + ["c","d"]` is a different request from `["b","a"] + ["c","d"]`. Order matters for the interleaved result, so it must matter for idempotency.

3. **SQLite is acceptable for the challenge**: The code uses SQLAlchemy's async API, so swapping to PostgreSQL requires only changing `DATABASE_URL`. No SQLite-specific SQL is used.

4. **Payload IDs are auto-incrementing integers**: Sufficient for a single-node service. In a distributed system, UUIDs would be preferred to avoid ID collisions.

5. **Empty lists are valid input**: `[] + []` produces an empty payload. This is a valid edge case, not an error.

---

## Design Decisions

### Architecture: Layered (not hexagonal)

Chose a simple three-layer architecture (`api/` → `domain/` → `infrastructure/`) over full hexagonal/ports-and-adapters. The service has a single external dependency (the transformer), making hexagonal overkill. If the service grew to integrate with multiple external systems, I'd extract explicit port interfaces.

### Caching: Database-backed, not in-memory

**Tradeoff**: Slower per-lookup than an in-memory dict or Redis, but:
- Survives process restarts (important for containers)
- Shared across workers if scaled horizontally
- No cache-DB consistency issues (the cache *is* the DB)

For higher throughput, add Redis as an L1 cache in front of the DB. The `_resolve_cache` function is designed to make this a drop-in change.

### Cache Key: Raw input string

The transformer's input string is the cache key (with a unique index). Alternatives considered:
- **Hash of input**: Saves storage for long strings but adds collision risk and makes debugging harder.
- **Normalized input**: Could merge "Hello" and "hello" if the transformer treats them identically, but this couples caching to transformer internals.

Raw string is the simplest correct approach.

### Idempotency: SHA-256 of canonical JSON

The idempotency key is `SHA256(json.dumps({"list_1": [...], "list_2": [...]}, sort_keys=True))`. This is:
- **Deterministic**: Same input always produces the same hash
- **Collision-resistant**: SHA-256 has negligible collision probability
- **Canonical**: `sort_keys=True` ensures consistent serialization

### Batch Cache Resolution

Instead of per-value get-or-create (N queries + N possible inserts), the service:
1. Fetches all existing cache entries in one `IN` query
2. Transforms all misses concurrently via `asyncio.gather`
3. Bulk-inserts new entries in one flush

This reduces DB round-trips from O(N) to O(1) and avoids SQLAlchemy's concurrent session flush issues.

### Normalized PayloadItem Table

Payloads store their result as JSON (for fast reads) *and* as normalized `PayloadItem` rows (for relational queries). This is intentional denormalization:
- **JSON column**: Fast serialization/deserialization for the API response
- **PayloadItem rows**: Enables queries like "which payloads contain this cached value?" without JSON parsing

---

## Future Improvements

1. **Redis L1 cache**: Add an in-memory cache layer for sub-millisecond lookups on hot values. The current `_resolve_cache` function cleanly separates concerns, making this a drop-in addition.

2. **Cache invalidation**: Currently the cache is append-only (appropriate for a deterministic transformer). If the transformer's behavior changes (model update, etc.), add a `version` column to `TransformCache` and invalidate by version.

3. **Rate limiting**: No rate limiting on POST. For production, add middleware or use a reverse proxy (nginx, envoy).

4. **Pagination for large payloads**: GET currently returns the full payload. For very large results, consider streaming or pagination.

5. **Background processing**: For very large inputs, accept the request immediately, return a `202 Accepted` with a job ID, and process asynchronously.

6. **Observability**: Add structured logging with correlation IDs, Prometheus metrics (cache hit rate, transform latency, payload sizes), and OpenTelemetry tracing.

7. **Concurrency control**: Under high concurrent load with overlapping inputs, two requests could simultaneously miss the cache for the same value and both insert. The unique constraint prevents duplicates but causes a retry. A distributed lock (Redis) or PostgreSQL advisory lock would handle this cleanly.

8. **Health check endpoint**: Add `GET /health` for container orchestration readiness/liveness probes.
