"""
Semantic Cache - PostgreSQL-backed caching for LLM responses.

Implements semantic deduplication for ARBITER fuzzy matching queries.
Before asking "Is X the same as Y?", we check if we've asked before.

Tables required:
  - semantic_cache (see migration 008_create_semantic_cache.sql)
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Any

import structlog


logger = structlog.get_logger(__name__)


# In-memory cache for development (replace with actual DB in production)
_CACHE_STORE: dict[str, dict] = {}


@dataclass
class CacheEntry:
    """A cached LLM response."""
    cache_key: str
    query_hash: str
    query_normalized: str
    response: str
    confidence: float
    model_used: str
    tokens_saved: int
    created_at: datetime
    expires_at: datetime
    hit_count: int = 0


class SemanticCache:
    """
    Semantic caching layer for LLM responses.
    
    Primary use case: ARBITER fuzzy matching
    - "Is 'Samsung TV 50in' the same as 'TV Samsung 50 pulgadas'?"
    - Cache the response to avoid repeated LLM calls for same comparisons.
    
    Features:
    - Normalized query hashing (order-independent for A vs B comparisons)
    - TTL-based expiration
    - Hit rate tracking
    - Cost savings estimation
    """
    
    DEFAULT_TTL_HOURS = 720  # 30 days
    
    def __init__(self, db_session=None):
        """
        Initialize cache.
        
        Args:
            db_session: Database session for PostgreSQL
        """
        self.db = db_session
        self.logger = structlog.get_logger(__name__)
    
    def _normalize_comparison(self, item_a: str, item_b: str) -> str:
        """
        Normalize a comparison query for consistent hashing.
        
        "Is A same as B?" should match "Is B same as A?"
        """
        # Lowercase and strip
        a_norm = item_a.lower().strip()
        b_norm = item_b.lower().strip()
        
        # Sort alphabetically for order-independence
        items = sorted([a_norm, b_norm])
        
        return f"{items[0]}||{items[1]}"
    
    def _compute_hash(self, normalized: str, context: str = "") -> str:
        """Compute SHA-256 hash of normalized query + context."""
        content = f"{normalized}::{context}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    async def get(
        self,
        item_a: str,
        item_b: str,
        context: str = "",
    ) -> CacheEntry | None:
        """
        Get cached response for a comparison.
        
        Args:
            item_a: First item to compare
            item_b: Second item to compare
            context: Additional context (e.g., product category)
            
        Returns:
            CacheEntry if found, None otherwise
        """
        normalized = self._normalize_comparison(item_a, item_b)
        query_hash = self._compute_hash(normalized, context)
        
        # Check in-memory cache
        if query_hash in _CACHE_STORE:
            entry_data = _CACHE_STORE[query_hash]
            
            # Check expiration
            expires_at = datetime.fromisoformat(entry_data["expires_at"])
            if expires_at > datetime.now(timezone.utc):
                # Update hit count
                entry_data["hit_count"] = entry_data.get("hit_count", 0) + 1
                
                self.logger.info(
                    "cache_hit",
                    query_hash=query_hash[:16],
                    hit_count=entry_data["hit_count"],
                    tokens_saved=entry_data.get("tokens_saved", 0),
                )
                
                return CacheEntry(
                    cache_key=query_hash,
                    query_hash=query_hash,
                    query_normalized=normalized,
                    response=entry_data["response"],
                    confidence=entry_data.get("confidence", 1.0),
                    model_used=entry_data.get("model_used", "unknown"),
                    tokens_saved=entry_data.get("tokens_saved", 0),
                    created_at=datetime.fromisoformat(entry_data["created_at"]),
                    expires_at=expires_at,
                    hit_count=entry_data["hit_count"],
                )
            else:
                # Expired, remove
                del _CACHE_STORE[query_hash]
        
        self.logger.debug("cache_miss", query_hash=query_hash[:16])
        return None
    
    async def set(
        self,
        item_a: str,
        item_b: str,
        response: str,
        confidence: float = 1.0,
        model_used: str = "unknown",
        tokens_used: int = 0,
        context: str = "",
        ttl_hours: int | None = None,
    ) -> CacheEntry:
        """
        Cache a comparison response.
        
        Args:
            item_a: First item compared
            item_b: Second item compared
            response: LLM response (typically "true", "false", or JSON)
            confidence: Confidence score (0-1)
            model_used: Model that generated the response
            tokens_used: Total tokens used (for cost tracking)
            context: Additional context
            ttl_hours: Time-to-live in hours
            
        Returns:
            Created CacheEntry
        """
        normalized = self._normalize_comparison(item_a, item_b)
        query_hash = self._compute_hash(normalized, context)
        
        now = datetime.now(timezone.utc)
        ttl = ttl_hours or self.DEFAULT_TTL_HOURS
        expires_at = now + timedelta(hours=ttl)
        
        entry_data = {
            "query_hash": query_hash,
            "query_normalized": normalized,
            "response": response,
            "confidence": confidence,
            "model_used": model_used,
            "tokens_saved": tokens_used,
            "created_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
            "hit_count": 0,
        }
        
        _CACHE_STORE[query_hash] = entry_data
        
        self.logger.info(
            "cache_set",
            query_hash=query_hash[:16],
            model=model_used,
            tokens=tokens_used,
            ttl_hours=ttl,
        )
        
        return CacheEntry(
            cache_key=query_hash,
            query_hash=query_hash,
            query_normalized=normalized,
            response=response,
            confidence=confidence,
            model_used=model_used,
            tokens_saved=tokens_used,
            created_at=now,
            expires_at=expires_at,
            hit_count=0,
        )
    
    async def get_or_compute(
        self,
        item_a: str,
        item_b: str,
        compute_fn,
        context: str = "",
        ttl_hours: int | None = None,
    ) -> tuple[str, bool, float]:
        """
        Get from cache or compute and cache.
        
        Args:
            item_a: First item
            item_b: Second item
            compute_fn: Async function to compute if cache miss
            context: Additional context
            ttl_hours: Cache TTL
            
        Returns:
            Tuple of (response, was_cached, cost_usd)
        """
        # Try cache first
        cached = await self.get(item_a, item_b, context)
        if cached:
            return cached.response, True, 0.0
        
        # Compute
        result = await compute_fn(item_a, item_b)
        
        response = result.get("content", "")
        tokens = result.get("usage", {})
        total_tokens = tokens.get("input_tokens", 0) + tokens.get("output_tokens", 0)
        cost = result.get("cost_usd", 0.0)
        model = result.get("model", "unknown")
        
        # Cache the result
        await self.set(
            item_a=item_a,
            item_b=item_b,
            response=response,
            confidence=1.0,
            model_used=model,
            tokens_used=total_tokens,
            context=context,
            ttl_hours=ttl_hours,
        )
        
        return response, False, cost
    
    async def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total_entries = len(_CACHE_STORE)
        total_hits = sum(e.get("hit_count", 0) for e in _CACHE_STORE.values())
        total_tokens_saved = sum(
            e.get("tokens_saved", 0) * e.get("hit_count", 0) 
            for e in _CACHE_STORE.values()
        )
        
        # Estimate cost savings (using GPT-4o-mini rates)
        cost_per_1k = 0.00015 + 0.0006  # input + output avg
        estimated_savings = (total_tokens_saved / 1000) * cost_per_1k
        
        return {
            "total_entries": total_entries,
            "total_hits": total_hits,
            "total_tokens_saved": total_tokens_saved,
            "estimated_savings_usd": estimated_savings,
        }
    
    async def clear_expired(self) -> int:
        """Remove expired entries. Returns count of removed entries."""
        now = datetime.now(timezone.utc)
        expired_keys = []
        
        for key, entry in _CACHE_STORE.items():
            expires_at = datetime.fromisoformat(entry["expires_at"])
            if expires_at <= now:
                expired_keys.append(key)
        
        for key in expired_keys:
            del _CACHE_STORE[key]
        
        if expired_keys:
            self.logger.info("cache_cleanup", removed=len(expired_keys))
        
        return len(expired_keys)


# Migration SQL for PostgreSQL
SEMANTIC_CACHE_MIGRATION = """
-- Migration 008: Create semantic_cache table
CREATE TABLE IF NOT EXISTS semantic_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Query identification
    query_hash VARCHAR(64) NOT NULL UNIQUE,
    query_normalized TEXT NOT NULL,
    context VARCHAR(255) DEFAULT '',
    
    -- Response
    response TEXT NOT NULL,
    confidence DECIMAL(3,2) DEFAULT 1.00,
    
    -- Tracking
    model_used VARCHAR(100),
    tokens_saved INT DEFAULT 0,
    hit_count INT DEFAULT 0,
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    last_hit_at TIMESTAMPTZ
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_cache_hash ON semantic_cache(query_hash);
CREATE INDEX IF NOT EXISTS idx_cache_expires ON semantic_cache(expires_at);

-- Cleanup function
CREATE OR REPLACE FUNCTION cleanup_expired_cache()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM semantic_cache WHERE expires_at < NOW();
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;
"""


def get_cache() -> SemanticCache:
    """Get singleton cache instance."""
    return SemanticCache()
