# ============================================
# ORTHOGONAL API - Production Dockerfile
# ============================================
# Multi-stage build for optimized image size
# Base: python:3.11-slim (~150MB final image)

# ===========================================
# STAGE 1: BUILDER
# ===========================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies (gcc, etc. for compiled wheels)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip wheel && \
    pip install --no-cache-dir -r requirements.txt

# ===========================================
# STAGE 2: RUNTIME
# ===========================================
FROM python:3.11-slim AS runtime

# Labels
LABEL org.opencontainers.image.title="ORTHOGONAL API"
LABEL org.opencontainers.image.description="Autonomous Operational Integrity Platform"
LABEL org.opencontainers.image.vendor="ORTHOGONAL Systems"
LABEL org.opencontainers.image.version="1.0.0"

WORKDIR /app

# Install runtime dependencies only (no compilers)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 orthogonal \
    && useradd --uid 1000 --gid orthogonal --shell /bin/bash --create-home orthogonal

# Copy virtual environment from builder (no compilers needed)
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=orthogonal:orthogonal src/ ./src/
COPY --chown=orthogonal:orthogonal app/ ./app/
COPY --chown=orthogonal:orthogonal migrations/ ./migrations/

# Switch to non-root user (SECURITY)
USER orthogonal

# Environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PROCTOR_ENV=production

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/v1/health || exit 1

# Expose port
EXPOSE 8000

# Default command (production with workers)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
