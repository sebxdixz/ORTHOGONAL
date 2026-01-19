# ============================================
# ORTHOGONAL WEB - Production Dockerfile
# ============================================
# Multi-stage build for Next.js standalone output
# Base: node:20-alpine (~100MB final image)

# ===========================================
# STAGE 1: DEPENDENCIES
# ===========================================
FROM node:20-alpine AS deps

RUN apk add --no-cache libc6-compat

WORKDIR /app

# Copy package files
COPY package.json package-lock.json* ./

# Install dependencies (clean install for reproducibility)
RUN npm ci --only=production

# ===========================================
# STAGE 2: BUILDER
# ===========================================
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependencies from deps stage
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# Set production environment for build
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production

# Build the application
RUN npm run build

# ===========================================
# STAGE 3: RUNNER (Production)
# ===========================================
FROM node:20-alpine AS runner

# Labels
LABEL org.opencontainers.image.title="ORTHOGONAL Web"
LABEL org.opencontainers.image.description="Autonomous Operational Integrity - Web Interface"
LABEL org.opencontainers.image.vendor="ORTHOGONAL Systems"
LABEL org.opencontainers.image.version="1.0.0"

WORKDIR /app

# Security: Create non-root user
RUN addgroup --system --gid 1000 orthogonal && \
    adduser --system --uid 1000 --ingroup orthogonal orthogonal

# Set production environment
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Copy standalone build output (Next.js output tracing)
COPY --from=builder --chown=orthogonal:orthogonal /app/.next/standalone ./
COPY --from=builder --chown=orthogonal:orthogonal /app/.next/static ./.next/static
COPY --from=builder --chown=orthogonal:orthogonal /app/public ./public

# Switch to non-root user (SECURITY)
USER orthogonal

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:3000 || exit 1

# Expose port
EXPOSE 3000

# Default command (uses built-in server.js from standalone)
CMD ["node", "server.js"]
