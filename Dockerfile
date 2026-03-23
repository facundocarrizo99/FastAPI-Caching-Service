# --- Build stage: install dependencies in isolation ---
FROM python:3.12-slim AS builder

WORKDIR /build

# Copy only dependency metadata first for layer caching.
# Dependencies change far less often than application code,
# so this layer is cached across most builds.
COPY pyproject.toml .

# Install dependencies into a prefix we can copy later.
# --no-deps avoids installing the project itself (which needs app/ source).
RUN pip install --no-cache-dir --prefix=/install \
    fastapi[standard]>=0.115.0 \
    uvicorn[standard]>=0.30.0 \
    "sqlalchemy[asyncio]>=2.0.0" \
    "aiosqlite>=0.20.0" \
    "pydantic>=2.0.0" \
    "pydantic-settings>=2.0.0"

# --- Runtime stage: lean final image ---
FROM python:3.12-slim

WORKDIR /app

# Bring in pre-installed dependencies from builder
COPY --from=builder /install /usr/local

# Copy application source
COPY . .

# Install the project itself (editable not needed in container)
RUN pip install --no-cache-dir --no-deps .

EXPOSE 8000

# Non-root user for security
RUN adduser --disabled-password --no-create-home appuser
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
