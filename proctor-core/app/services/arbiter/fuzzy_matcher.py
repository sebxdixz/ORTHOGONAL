"""
ARBITER Fuzzy Matcher - Semantic product matching using LLM.

Uses cached LLM calls for semantic similarity comparisons.
Example: "Is 'TV Samsung 50' the same as 'Samsung LED TV 50in'?"

Routing: Groq LLaMA 70B (fast) or GPT-4o-mini (fallback)
Target latency: < 500ms
"""

import json
import re
from dataclasses import dataclass
from typing import Any

import structlog

from app.core.llm_factory import (
    ModelRouter,
    AgentType,
    TaskComplexity,
    get_router,
)
from app.core.semantic_cache import SemanticCache, get_cache


logger = structlog.get_logger(__name__)


@dataclass
class MatchResult:
    """Result of a fuzzy match comparison."""
    is_match: bool
    confidence: float  # 0.0 - 1.0
    reasoning: str
    cached: bool
    cost_usd: float
    model_used: str


class FuzzyMatcher:
    """
    Semantic product/item matching using LLM.
    
    Use cases:
    - Product name matching across systems
    - Vendor name normalization
    - SKU/item description matching
    
    Features:
    - Semantic cache to avoid repeated LLM calls
    - Fast inference via Groq
    - Structured JSON output
    """
    
    MATCH_PROMPT = """You are a product matching expert. Determine if these two items refer to the same product.

Item A: {item_a}
Item B: {item_b}
{context}

Consider:
- Brand names (Samsung, Sony, etc.)
- Model numbers
- Specifications (size, capacity, color)
- Common abbreviations and variations
- Language differences (English/Spanish)

Respond with JSON only:
{{
  "is_match": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}"""

    SYSTEM_PROMPT = """You are a precise product matching system. 
Return ONLY valid JSON, no markdown, no explanations outside the JSON structure.
Be strict: only mark as match if you are confident they are the SAME product."""

    def __init__(
        self,
        router: ModelRouter | None = None,
        cache: SemanticCache | None = None,
    ):
        """
        Initialize matcher.
        
        Args:
            router: Model router (uses default if not provided)
            cache: Semantic cache (uses default if not provided)
        """
        self.router = router or get_router()
        self.cache = cache or get_cache()
        self.logger = structlog.get_logger(__name__)
    
    def _normalize(self, text: str) -> str:
        """Normalize text for comparison."""
        # Lowercase
        text = text.lower().strip()
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove common noise
        text = re.sub(r'[^\w\s\-\.]', '', text)
        return text
    
    def _quick_match(self, item_a: str, item_b: str) -> bool | None:
        """
        Quick deterministic match before calling LLM.
        
        Returns:
            True/False if definitive, None if LLM needed
        """
        norm_a = self._normalize(item_a)
        norm_b = self._normalize(item_b)
        
        # Exact match
        if norm_a == norm_b:
            return True
        
        # One is substring of other (with significant length)
        if len(norm_a) > 10 and len(norm_b) > 10:
            if norm_a in norm_b or norm_b in norm_a:
                # Check if the substring is significant
                shorter = min(len(norm_a), len(norm_b))
                longer = max(len(norm_a), len(norm_b))
                if shorter / longer > 0.7:
                    return True
        
        # Completely different lengths suggest mismatch
        if len(norm_a) > 0 and len(norm_b) > 0:
            ratio = min(len(norm_a), len(norm_b)) / max(len(norm_a), len(norm_b))
            if ratio < 0.3:
                return False
        
        # Need LLM
        return None
    
    async def match(
        self,
        item_a: str,
        item_b: str,
        context: str = "",
        use_cache: bool = True,
    ) -> MatchResult:
        """
        Compare two items for semantic match.
        
        Args:
            item_a: First item description
            item_b: Second item description
            context: Additional context (e.g., "product category: electronics")
            use_cache: Whether to use semantic cache
            
        Returns:
            MatchResult with match decision and confidence
        """
        self.logger.debug(
            "fuzzy_match_request",
            item_a=item_a[:50],
            item_b=item_b[:50],
        )
        
        # Try quick deterministic match first
        quick_result = self._quick_match(item_a, item_b)
        if quick_result is not None:
            self.logger.info(
                "quick_match",
                result=quick_result,
                item_a=item_a[:30],
                item_b=item_b[:30],
            )
            return MatchResult(
                is_match=quick_result,
                confidence=0.99 if quick_result else 0.85,
                reasoning="Deterministic match based on text similarity",
                cached=False,
                cost_usd=0.0,
                model_used="python-native",
            )
        
        # Check cache
        if use_cache:
            cached = await self.cache.get(item_a, item_b, context)
            if cached:
                try:
                    data = json.loads(cached.response)
                    return MatchResult(
                        is_match=data.get("is_match", False),
                        confidence=data.get("confidence", 0.5),
                        reasoning=data.get("reasoning", "Cached response"),
                        cached=True,
                        cost_usd=0.0,
                        model_used=cached.model_used,
                    )
                except json.JSONDecodeError:
                    pass  # Cache corrupted, continue to LLM
        
        # Call LLM
        client = self.router.get_client(AgentType.ARBITER, TaskComplexity.FUZZY)
        
        context_str = f"\nContext: {context}" if context else ""
        prompt = self.MATCH_PROMPT.format(
            item_a=item_a,
            item_b=item_b,
            context=context_str,
        )
        
        try:
            result = await client.complete(
                prompt=prompt,
                system=self.SYSTEM_PROMPT,
                json_mode=True,
                temperature=0.0,
            )
            
            content = result["content"]
            cost = result.get("cost_usd", 0.0)
            model = result.get("model", "unknown")
            tokens = result.get("usage", {})
            total_tokens = tokens.get("input_tokens", 0) + tokens.get("output_tokens", 0)
            
            # Parse response
            try:
                data = json.loads(content)
                is_match = data.get("is_match", False)
                confidence = float(data.get("confidence", 0.5))
                reasoning = data.get("reasoning", "")
            except json.JSONDecodeError:
                # Try to extract from text
                is_match = "true" in content.lower()
                confidence = 0.5
                reasoning = "Failed to parse JSON response"
            
            # Cache the result
            if use_cache:
                await self.cache.set(
                    item_a=item_a,
                    item_b=item_b,
                    response=json.dumps({
                        "is_match": is_match,
                        "confidence": confidence,
                        "reasoning": reasoning,
                    }),
                    confidence=confidence,
                    model_used=model,
                    tokens_used=total_tokens,
                    context=context,
                )
            
            self.logger.info(
                "fuzzy_match_complete",
                is_match=is_match,
                confidence=confidence,
                model=model,
                cost=cost,
            )
            
            return MatchResult(
                is_match=is_match,
                confidence=confidence,
                reasoning=reasoning,
                cached=False,
                cost_usd=cost,
                model_used=model,
            )
            
        except Exception as e:
            self.logger.exception("fuzzy_match_failed", error=str(e))
            # Conservative fallback: don't match if uncertain
            return MatchResult(
                is_match=False,
                confidence=0.0,
                reasoning=f"Error: {str(e)}",
                cached=False,
                cost_usd=0.0,
                model_used="error",
            )
    
    async def batch_match(
        self,
        pairs: list[tuple[str, str]],
        context: str = "",
    ) -> list[MatchResult]:
        """
        Match multiple pairs.
        
        Args:
            pairs: List of (item_a, item_b) tuples
            context: Shared context for all comparisons
            
        Returns:
            List of MatchResults in same order
        """
        results = []
        
        for item_a, item_b in pairs:
            result = await self.match(item_a, item_b, context)
            results.append(result)
        
        return results
