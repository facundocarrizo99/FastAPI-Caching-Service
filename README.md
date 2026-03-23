# FastAPI Caching Service

A production-grade FastAPI microservice that transforms, interleaves, and caches string payloads. Built with async I/O, deterministic idempotency, and a database-backed cache that survives restarts.

## The Problem

You have two lists of strings and an expensive external transformer. You need to:
1. Transform every string (simulating a slow ML/NLP service call)
2. Interleave the results: `A1, B1, A2, B2, ...`
3. Cache aggressively — never transform the same string twice
4. Be idempotent — identical inputs always return the same payload ID

This service does all of that with O(1) database round-trips for cached values, concurrent async transforms for cache misses, and SHA-256-based request deduplication.

## Key Features

- **Database-backed transform cache** — survives restarts, shared across workers
- **Batch cache resolution** — single `IN` query + `asyncio.gather` for misses
- **Request idempotency** — SHA-256 hash of canonical input as deduplication key
- **Async end-to-end** — non-blocking I/O from HTTP to database
- **Clean layered architecture** — API, domain, infrastructure cleanly separated
- **Zero-ops local dev** — SQLite by default, PostgreSQL-ready via config

## Architecture

```
┌─────────────────────────────────────────────┐
│                  FastAPI                     │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  │
│  │  routes   │  │  health   │  │  schemas  │  │  ← API Layer (validation, HTTP)
│  └────┬─────┘  └──────────┘  └───────────┘  │
│       │                                      │
│  ┌────▼─────────────────────────────────┐   │
│  │         domain/service.py             │   │  ← Domain Layer (business logic)
│  │  • compute_input_hash (idempotency)   │   │
│  │  • _resolve_cache (batch caching)     │   │
│  │  • create_payload / get_payload       │   │
│  └────┬──────────────┬──────────────┘   │
│       │              │                   │
│  ┌────▼────┐   ┌─────▼──────┐  ┌──────┐ │
│  │  models  │   │ transformer │  │  db  │ │   ← Infrastructure Layer
│  └─────────┘   └────────────┘  └──────┘ │
└─────────────────────────────────────────────┘
```

**Data flow for `POST /payload`:**
1. Validate input (schemas) → compute idempotency hash
2. Check for existing payload → return immediately if found
3. Deduplicate strings across both lists
4. Batch-fetch cached transforms (single `IN` query)
5. Transform cache misses concurrently (`asyncio.gather`)
6. Bulk-insert new cache entries
7. Interleave results, persist payload, return

## Tech Stack

| Component | Choice | Why |
|-----------|--------|-----|
| Framework | FastAPI | Async-native, auto OpenAPI docs, DI system |
| ORM | SQLAlchemy 2.0 (async) | Type-safe, DB-agnostic, mature |
| Database | SQLite (dev) / PostgreSQL (prod) | Zero-ops locally, swap via env var |
| Validation | Pydantic v2 | Fast, declarative, integrates with FastAPI |
| Testing | pytest + httpx | Async-native, ASGI test client |
| Linting | Ruff | Fast, replaces flake8 + isort + pyupgrade |

## Quick Start

### With Docker (recommended)
```bash
docker compose up --build
# API at http://localhost:8000
# Docs at http://localhost:8000/docs
```

### Without Docker
```bash
python -m venv .venv && source .venv/bin/activate
make dev      # Install all dependencies
make run      # Start with hot reload
```

## Environment Setup

```bash
cp .env.example .env
# Edit .env to customize settings
```

All environment variables are prefixed with `APP_` to avoid collisions:

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_DATABASE_URL` | `sqlite+aiosqlite:///payload.db` | Database connection string |
| `APP_TRANSFORMER_LATENCY` | `0.05` | Simulated transform delay (seconds) |
| `APP_LOG_LEVEL` | `INFO` | Logging level |

## API Reference

### `POST /payload` — Create Payload

```bash
curl -X POST http://localhost:8000/payload \
  -H "Content-Type: application/json" \
  -d '{"list_1": ["hello", "world"], "list_2": ["foo", "bar"]}'
```

**Response** `201 Created`:
```json
{"id": 1, "result": ["HELLO", "FOO", "WORLD", "BAR"]}
```

**Idempotent**: submitting the same input again returns the same `id`.

**Validation**: `list_1` and `list_2` must have equal length (422 otherwise).

### `GET /payload/{id}` — Read Payload

```bash
curl http://localhost:8000/payload/1
```

**Response** `200 OK`:
```json
{"id": 1, "result": ["HELLO", "FOO", "WORLD", "BAR"]}
```

Returns `404` if the payload ID doesn't exist.

### `GET /health` — Liveness Probe

Returns `200` if the process is running.

### `GET /health/ready` — Readiness Probe

Returns `200` if the database is reachable.

## Testing

```bash
make test         # Run all 27 tests
pytest -v         # Verbose output
pytest tests/unit # Unit tests only
```

Tests use an in-memory SQLite database — no external dependencies, full isolation per test.

| Suite | Tests | What it covers |
|-------|-------|----------------|
| `unit/test_transformer.py` | 5 | Transform determinism, edge cases |
| `unit/test_service.py` | 9 | Hashing, caching, interleaving, idempotency |
| `integration/test_api.py` | 9 | Full HTTP stack, validation, error codes |
| `integration/test_health.py` | 2 | Health endpoints |

A Postman collection is available at `docs/postman_collection.json` for manual testing.

## Project Structure

```
.
├── app/
│   ├── api/                  # HTTP layer — thin controllers
│   │   ├── health.py         #   Health/readiness probes
│   │   ├── routes.py         #   Payload CRUD endpoints
│   │   └── schemas.py        #   Pydantic request/response models
│   ├── core/                 # Configuration
│   │   └── config.py         #   Settings from env vars
│   ├── domain/               # Business logic — no HTTP awareness
│   │   └── service.py        #   Caching, hashing, interleaving
│   ├── infrastructure/       # External concerns
│   │   ├── database.py       #   Engine, session factory
│   │   ├── models.py         #   SQLAlchemy ORM models
│   │   └── transformer.py    #   Simulated external service
│   └── main.py               # App entrypoint, lifespan
├── tests/
│   ├── unit/                 # Fast, no I/O
│   └── integration/          # Full stack with in-memory DB
├── docs/
│   └── postman_collection.json
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── pyproject.toml
└── .env.example
```

## Available Scripts

```bash
make help     # Show all commands
make install  # Install production deps
make dev      # Install all deps (including test/lint tools)
make run      # Start dev server with hot reload
make test     # Run test suite
make lint     # Check code style
make format   # Auto-format code
make docker   # Build and run with Docker Compose
make clean    # Remove build artifacts
```

## Database Schema

Three tables with intentional denormalization for read performance:

- **`transform_cache`** — One row per unique input string. Indexed on `input_value` for fast lookups.
- **`payloads`** — One row per unique request. `input_hash` (SHA-256) is the idempotency key. `result` stores the interleaved output as JSON for fast reads.
- **`payload_items`** — Normalized join table preserving order. Enables relational queries without JSON parsing.

## Design Decisions

| Decision | Tradeoff | Rationale |
|----------|----------|-----------|
| DB-backed cache (not Redis/memory) | Slower per-lookup | Survives restarts, shared across workers, no consistency issues |
| Raw string as cache key | More storage for long strings | Simplest correct approach, no collision risk, debuggable |
| SHA-256 idempotency key | 64-char overhead per payload | Negligible collision probability, deterministic, canonical |
| Batch cache resolution | More complex than per-value | Reduces DB round-trips from O(N) to O(1), avoids concurrent flush bugs |
| JSON + normalized storage | Duplicated data | JSON for fast reads, normalized rows for relational queries |
| Layered (not hexagonal) | Less formal ports/adapters | Single external dependency makes hexagonal overkill |

## Deployment Notes

- **SQLite → PostgreSQL**: Change `APP_DATABASE_URL` to `postgresql+asyncpg://...` and add `asyncpg` to dependencies. No code changes needed.
- **Horizontal scaling**: The DB-backed cache is already shared. Add Redis L1 for sub-ms reads.
- **Container orchestration**: Health probes at `/health` (liveness) and `/health/ready` (readiness) with configurable intervals in `docker-compose.yml`.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Install dev dependencies: `make dev`
4. Make your changes
5. Run `make lint` and `make test`
6. Commit with clear, atomic messages
7. Open a pull request

## Future Improvements

1. **Redis L1 cache** — Sub-millisecond lookups for hot values. The `_resolve_cache` function is designed for this drop-in.
2. **Cache versioning** — Add a `version` column to invalidate when the transformer changes.
3. **Rate limiting** — Middleware or reverse proxy for production.
4. **Async job processing** — Return `202 Accepted` for large inputs, process in background.
5. **OpenTelemetry** — Distributed tracing, Prometheus metrics (cache hit rate, latency histograms).
6. **Concurrency control** — Advisory locks for overlapping cache writes under high load.

## License

MIT
