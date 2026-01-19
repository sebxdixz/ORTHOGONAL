"""
LLM Factory & Model Router - Cost-Optimized Model Selection

Implements Model Cascading Strategy for ORTHOGONAL platform:
- PROCTOR: Vision (Claude Sonnet) → Extraction (GPT-4o-mini)
- ARBITER: Math (Python Native) → Fuzzy Matching (Groq/GPT-4o-mini)

Cost targets: 80%+ margin per transaction
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Any, Literal

import structlog

from app.core.config import settings


logger = structlog.get_logger(__name__)


# =============================================================================
# ENUMS & TYPES
# =============================================================================

class TaskComplexity(str, Enum):
    """Task complexity levels for model routing."""
    VISION = "vision"          # OCR, document reading, image analysis
    HIGH = "high"              # Complex reasoning, multi-step logic
    LOW = "low"                # Simple extraction, formatting
    FUZZY = "fuzzy"            # Semantic matching, similarity
    DETERMINISTIC = "native"   # Math, rules - NO LLM


class AgentType(str, Enum):
    """Agent identifiers."""
    PROCTOR = "proctor"
    ARBITER = "arbiter"


class ModelProvider(str, Enum):
    """Supported LLM providers."""
    DEEPSEEK = "deepseek"
    MISTRAL = "mistral"
    GOOGLE = "google"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GROQ = "groq"
    NATIVE = "native"  # Python-only, no LLM


class ModelTier(str, Enum):
    """Model tiers for routing."""
    DEFAULT = "default"      # Low cost, high speed
    REASONING = "reasoning"  # Complex logic
    VISION = "vision"        # Document understanding
    ELITE = "elite"          # Last resort, highest quality


# =============================================================================
# MODEL REGISTRY - Cost & Capability Matrix
# =============================================================================

@dataclass
class ModelSpec:
    """Specification for a model."""
    provider: ModelProvider
    model_id: str
    cost_per_1k_input: float   # USD
    cost_per_1k_output: float  # USD
    max_tokens: int
    supports_vision: bool = False
    supports_json_mode: bool = False
    avg_latency_ms: int = 1000
    
    @property
    def cost_score(self) -> float:
        """Lower is cheaper. Weighted average of I/O costs."""
        return (self.cost_per_1k_input * 0.7) + (self.cost_per_1k_output * 0.3)


# Model Registry - Updated Jan 2026 (SOTA Models)
MODEL_REGISTRY: dict[str, ModelSpec] = {
    # =========================================================================
    # DEFAULT TIER - Low Cost / High Speed
    # =========================================================================
    "deepseek-v3": ModelSpec(
        provider=ModelProvider.DEEPSEEK,
        model_id="deepseek-chat",
        cost_per_1k_input=0.00014,   # $0.14/M input
        cost_per_1k_output=0.00028,  # $0.28/M output
        max_tokens=65536,
        supports_vision=False,
        supports_json_mode=True,
        avg_latency_ms=400,
    ),
    "gpt-4o-mini": ModelSpec(
        provider=ModelProvider.OPENAI,
        model_id="gpt-4o-mini",
        cost_per_1k_input=0.00015,
        cost_per_1k_output=0.0006,
        max_tokens=16384,
        supports_vision=True,
        supports_json_mode=True,
        avg_latency_ms=600,
    ),
    
    # =========================================================================
    # REASONING TIER - Complex Logic (Chain-of-Thought)
    # =========================================================================
    "deepseek-r1": ModelSpec(
        provider=ModelProvider.DEEPSEEK,
        model_id="deepseek-reasoner",
        cost_per_1k_input=0.00055,   # $0.55/M input
        cost_per_1k_output=0.00219,  # $2.19/M output
        max_tokens=65536,
        supports_vision=False,
        supports_json_mode=True,
        avg_latency_ms=3000,  # Slower due to reasoning
    ),
    
    # =========================================================================
    # VISION TIER - Document Understanding
    # =========================================================================
    "mistral-ocr": ModelSpec(
        provider=ModelProvider.MISTRAL,
        model_id="mistral-ocr-latest",
        cost_per_1k_input=0.001,     # Estimated
        cost_per_1k_output=0.001,
        max_tokens=8192,
        supports_vision=True,
        supports_json_mode=True,
        avg_latency_ms=1500,
    ),
    
    # =========================================================================
    # ELITE TIER - Last Resort (Highest Quality)
    # =========================================================================
    "gemini-3-pro": ModelSpec(
        provider=ModelProvider.GOOGLE,
        model_id="gemini-3-pro",
        cost_per_1k_input=0.00125,   # $1.25/M input
        cost_per_1k_output=0.005,    # $5.00/M output
        max_tokens=32768,
        supports_vision=True,
        supports_json_mode=True,
        avg_latency_ms=2000,
    ),
    
    # =========================================================================
    # LEGACY (Fallback / Compatibility)
    # =========================================================================
    "claude-3-5-sonnet": ModelSpec(
        provider=ModelProvider.ANTHROPIC,
        model_id="claude-3-5-sonnet-20241022",
        cost_per_1k_input=0.003,
        cost_per_1k_output=0.015,
        max_tokens=8192,
        supports_vision=True,
        supports_json_mode=True,
        avg_latency_ms=2500,
    ),
    "gpt-4o": ModelSpec(
        provider=ModelProvider.OPENAI,
        model_id="gpt-4o",
        cost_per_1k_input=0.005,
        cost_per_1k_output=0.015,
        max_tokens=4096,
        supports_vision=True,
        supports_json_mode=True,
        avg_latency_ms=2000,
    ),
    "llama3-70b-groq": ModelSpec(
        provider=ModelProvider.GROQ,
        model_id="llama3-70b-8192",
        cost_per_1k_input=0.00059,
        cost_per_1k_output=0.00079,
        max_tokens=8192,
        supports_vision=False,
        supports_json_mode=True,
        avg_latency_ms=300,
    ),
    
    # Native (no cost)
    "python-native": ModelSpec(
        provider=ModelProvider.NATIVE,
        model_id="python-native",
        cost_per_1k_input=0.0,
        cost_per_1k_output=0.0,
        max_tokens=0,
        supports_vision=False,
        supports_json_mode=False,
        avg_latency_ms=10,
    ),
}


# =============================================================================
# ROUTING RULES - Jan 2026 SOTA Configuration
# =============================================================================

# Tier-based routing (primary selection)
TIER_ROUTING: dict[ModelTier, str] = {
    ModelTier.DEFAULT: "deepseek-v3",      # Low cost, high speed
    ModelTier.REASONING: "deepseek-r1",    # Complex logic with CoT
    ModelTier.VISION: "mistral-ocr",       # Document understanding
    ModelTier.ELITE: "gemini-3-pro",       # Last resort, highest quality
}

# Agent + Task → Tier mapping
ROUTING_RULES: dict[tuple[AgentType, TaskComplexity], str] = {
    # PROCTOR Rules
    (AgentType.PROCTOR, TaskComplexity.VISION): "mistral-ocr",       # VISION TIER
    (AgentType.PROCTOR, TaskComplexity.HIGH): "deepseek-v3",         # DEFAULT TIER
    (AgentType.PROCTOR, TaskComplexity.LOW): "deepseek-v3",          # DEFAULT TIER
    
    # ARBITER Rules
    (AgentType.ARBITER, TaskComplexity.DETERMINISTIC): "python-native",  # NO LLM
    (AgentType.ARBITER, TaskComplexity.HIGH): "deepseek-r1",         # REASONING TIER (AnomalyDetection)
    (AgentType.ARBITER, TaskComplexity.FUZZY): "deepseek-v3",        # DEFAULT TIER
    (AgentType.ARBITER, TaskComplexity.LOW): "deepseek-v3",          # DEFAULT TIER
}

# Fallback chain if primary unavailable
FALLBACK_CHAIN: dict[str, list[str]] = {
    # DEFAULT TIER fallbacks
    "deepseek-v3": ["gpt-4o-mini", "llama3-70b-groq"],
    
    # REASONING TIER fallbacks
    "deepseek-r1": ["gpt-4o", "gemini-3-pro"],
    
    # VISION TIER fallbacks
    "mistral-ocr": ["claude-3-5-sonnet", "gpt-4o"],
    
    # ELITE TIER fallbacks
    "gemini-3-pro": ["claude-3-5-sonnet", "gpt-4o"],
    
    # Legacy fallbacks
    "gpt-4o-mini": ["deepseek-v3", "llama3-70b-groq"],
    "claude-3-5-sonnet": ["mistral-ocr", "gpt-4o"],
}

# Data residency requirements (force specific provider)
DATA_RESIDENCY_OVERRIDES: dict[str, str] = {
    "USA": "gpt-4o-mini",      # If client requires USA data residency
    "EU": "mistral-ocr",       # Mistral is EU-based
    "CHINA": "deepseek-v3",    # DeepSeek is China-based
}


# =============================================================================
# LLM CLIENT INTERFACES
# =============================================================================

class BaseLLMClient(ABC):
    """Abstract base for LLM clients."""
    
    def __init__(self, model_spec: ModelSpec):
        self.spec = model_spec
        self.logger = structlog.get_logger(__name__)
    
    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """
        Generate completion.
        
        Returns:
            {
                "content": str,
                "usage": {"input_tokens": int, "output_tokens": int},
                "model": str,
                "cost_usd": float,
            }
        """
        pass
    
    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost in USD."""
        input_cost = (input_tokens / 1000) * self.spec.cost_per_1k_input
        output_cost = (output_tokens / 1000) * self.spec.cost_per_1k_output
        return input_cost + output_cost


class AnthropicClient(BaseLLMClient):
    """Anthropic Claude client."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("anthropic package required: pip install anthropic")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        import base64
        
        messages = []
        content = []
        
        # Add images if provided
        if images:
            for img in images:
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": base64.b64encode(img).decode(),
                    }
                })
        
        content.append({"type": "text", "text": prompt})
        messages.append({"role": "user", "content": content})
        
        kwargs = {
            "model": self.spec.model_id,
            "max_tokens": max_tokens or self.spec.max_tokens,
            "messages": messages,
            "temperature": temperature,
        }
        
        if system:
            kwargs["system"] = system
        
        self.logger.debug("anthropic_request", model=self.spec.model_id)
        
        response = self.client.messages.create(**kwargs)
        
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        self.logger.info(
            "anthropic_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        
        return {
            "content": response.content[0].text,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }


class OpenAIClient(BaseLLMClient):
    """OpenAI GPT client."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("openai package required: pip install openai")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        import base64
        
        messages = []
        
        if system:
            messages.append({"role": "system", "content": system})
        
        content = []
        
        # Add images if provided
        if images:
            for img in images:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{base64.b64encode(img).decode()}"
                    }
                })
        
        content.append({"type": "text", "text": prompt})
        messages.append({"role": "user", "content": content})
        
        kwargs = {
            "model": self.spec.model_id,
            "messages": messages,
            "max_tokens": max_tokens or self.spec.max_tokens,
            "temperature": temperature,
        }
        
        if json_mode and self.spec.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        
        self.logger.debug("openai_request", model=self.spec.model_id)
        
        response = self.client.chat.completions.create(**kwargs)
        
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        self.logger.info(
            "openai_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        
        return {
            "content": response.choices[0].message.content,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }


class GroqClient(BaseLLMClient):
    """Groq LLaMA client - Ultra-fast inference."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                from groq import Groq
                self._client = Groq(api_key=self.api_key)
            except ImportError:
                raise ImportError("groq package required: pip install groq")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if images:
            raise ValueError("Groq LLaMA models do not support vision")
        
        messages = []
        
        if system:
            messages.append({"role": "system", "content": system})
        
        messages.append({"role": "user", "content": prompt})
        
        kwargs = {
            "model": self.spec.model_id,
            "messages": messages,
            "max_tokens": max_tokens or self.spec.max_tokens,
            "temperature": temperature,
        }
        
        if json_mode and self.spec.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        
        self.logger.debug("groq_request", model=self.spec.model_id)
        
        response = self.client.chat.completions.create(**kwargs)
        
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        self.logger.info(
            "groq_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            latency_estimate_ms=self.spec.avg_latency_ms,
        )
        
        return {
            "content": response.choices[0].message.content,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }


class DeepSeekClient(BaseLLMClient):
    """DeepSeek client - OpenAI-compatible API."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(
                    api_key=self.api_key,
                    base_url="https://api.deepseek.com/v1",
                )
            except ImportError:
                raise ImportError("openai package required: pip install openai")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if images:
            raise ValueError("DeepSeek models do not support vision")
        
        messages = []
        
        if system:
            messages.append({"role": "system", "content": system})
        
        messages.append({"role": "user", "content": prompt})
        
        kwargs = {
            "model": self.spec.model_id,
            "messages": messages,
            "max_tokens": max_tokens or min(self.spec.max_tokens, 8192),
            "temperature": temperature,
        }
        
        if json_mode and self.spec.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        
        self.logger.debug("deepseek_request", model=self.spec.model_id)
        
        response = self.client.chat.completions.create(**kwargs)
        
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        # Extract reasoning tokens if R1 model
        reasoning_content = None
        if hasattr(response.choices[0].message, 'reasoning_content'):
            reasoning_content = response.choices[0].message.reasoning_content
        
        self.logger.info(
            "deepseek_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            has_reasoning=reasoning_content is not None,
        )
        
        result = {
            "content": response.choices[0].message.content,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }
        
        if reasoning_content:
            result["reasoning"] = reasoning_content
        
        return result


class MistralClient(BaseLLMClient):
    """Mistral client - Vision/OCR specialist."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                from mistralai import Mistral
                self._client = Mistral(api_key=self.api_key)
            except ImportError:
                raise ImportError("mistralai package required: pip install mistralai")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        import base64
        
        messages = []
        
        if system:
            messages.append({"role": "system", "content": system})
        
        # Build content with images for OCR
        if images and self.spec.supports_vision:
            content = []
            for img in images:
                content.append({
                    "type": "image_url",
                    "image_url": f"data:image/png;base64,{base64.b64encode(img).decode()}"
                })
            content.append({"type": "text", "text": prompt})
            messages.append({"role": "user", "content": content})
        else:
            messages.append({"role": "user", "content": prompt})
        
        self.logger.debug("mistral_request", model=self.spec.model_id)
        
        response = self.client.chat.complete(
            model=self.spec.model_id,
            messages=messages,
            max_tokens=max_tokens or self.spec.max_tokens,
            temperature=temperature,
        )
        
        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        self.logger.info(
            "mistral_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        
        return {
            "content": response.choices[0].message.content,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }


class GoogleClient(BaseLLMClient):
    """Google Gemini client - Elite tier."""
    
    def __init__(self, model_spec: ModelSpec, api_key: str):
        super().__init__(model_spec)
        self.api_key = api_key
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self._client = genai.GenerativeModel(self.spec.model_id)
            except ImportError:
                raise ImportError("google-generativeai package required: pip install google-generativeai")
        return self._client
    
    async def complete(
        self,
        prompt: str,
        system: str | None = None,
        images: list[bytes] | None = None,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        import google.generativeai as genai
        
        # Build content
        content = []
        
        if images and self.spec.supports_vision:
            from PIL import Image
            import io
            for img in images:
                pil_image = Image.open(io.BytesIO(img))
                content.append(pil_image)
        
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        content.append(full_prompt)
        
        self.logger.debug("google_request", model=self.spec.model_id)
        
        generation_config = genai.GenerationConfig(
            max_output_tokens=max_tokens or self.spec.max_tokens,
            temperature=temperature,
        )
        
        if json_mode:
            generation_config.response_mime_type = "application/json"
        
        response = self.client.generate_content(
            content,
            generation_config=generation_config,
        )
        
        # Estimate tokens (Gemini doesn't always return exact counts)
        input_tokens = response.usage_metadata.prompt_token_count if hasattr(response, 'usage_metadata') else 0
        output_tokens = response.usage_metadata.candidates_token_count if hasattr(response, 'usage_metadata') else 0
        cost = self._calculate_cost(input_tokens, output_tokens)
        
        self.logger.info(
            "google_response",
            model=self.spec.model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        
        return {
            "content": response.text,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "model": self.spec.model_id,
            "cost_usd": cost,
        }


class NativeClient(BaseLLMClient):
    """
    Placeholder for native Python operations.
    
    This should NOT be used for LLM calls - it's a marker
    that the task should use deterministic Python code.
    """
    
    def __init__(self, model_spec: ModelSpec):
        super().__init__(model_spec)
    
    async def complete(self, *args, **kwargs) -> dict[str, Any]:
        raise RuntimeError(
            "NativeClient should not be called for completions. "
            "Use ArbiterMathEngine for deterministic calculations."
        )


# =============================================================================
# MODEL ROUTER
# =============================================================================

class ModelRouter:
    """
    Intelligent model router for cost-optimized inference.
    
    Usage:
        router = ModelRouter()
        client = router.get_client(AgentType.PROCTOR, TaskComplexity.VISION)
        result = await client.complete(prompt, images=[pdf_bytes])
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.logger = structlog.get_logger(__name__)
        self._clients: dict[str, BaseLLMClient] = {}
        self._api_keys = self._load_api_keys()
        self._initialized = True
        
        self.logger.info(
            "model_router_initialized",
            available_providers=[
                p for p in ["anthropic", "openai", "groq"]
                if self._api_keys.get(p)
            ],
        )
    
    def _load_api_keys(self) -> dict[str, str]:
        """Load API keys from settings."""
        keys = {}
        
        def extract_key(key_obj):
            if key_obj is None:
                return None
            return key_obj.get_secret_value() if hasattr(key_obj, 'get_secret_value') else key_obj
        
        # DeepSeek (PRIMARY - Default Tier)
        keys["deepseek"] = extract_key(getattr(settings, 'deepseek_api_key', None))
        
        # Mistral (VISION Tier)
        keys["mistral"] = extract_key(getattr(settings, 'mistral_api_key', None))
        
        # Google (ELITE Tier)
        keys["google"] = extract_key(getattr(settings, 'google_api_key', None))
        
        # OpenAI (Fallback)
        keys["openai"] = extract_key(getattr(settings, 'openai_api_key', None))
        
        # Anthropic (Legacy)
        keys["anthropic"] = extract_key(getattr(settings, 'anthropic_api_key', None))
        
        # Groq (Legacy)
        keys["groq"] = extract_key(getattr(settings, 'groq_api_key', None))
        
        # Filter out None values
        return {k: v for k, v in keys.items() if v}
    
    def get_model_for_task(
        self,
        agent: AgentType,
        task: TaskComplexity,
    ) -> str:
        """Get the optimal model name for a given agent+task."""
        key = (agent, task)
        
        if key not in ROUTING_RULES:
            self.logger.warning(
                "no_routing_rule",
                agent=agent,
                task=task,
                fallback="gpt-4o-mini",
            )
            return "gpt-4o-mini"
        
        return ROUTING_RULES[key]
    
    def _create_client(self, model_name: str) -> BaseLLMClient:
        """Create a client for the specified model."""
        if model_name not in MODEL_REGISTRY:
            raise ValueError(f"Unknown model: {model_name}")
        
        spec = MODEL_REGISTRY[model_name]
        
        # PRIMARY TIER: DeepSeek (Default + Reasoning)
        if spec.provider == ModelProvider.DEEPSEEK:
            key = self._api_keys.get("deepseek")
            if not key:
                raise ValueError("DEEPSEEK_API_KEY not configured")
            return DeepSeekClient(spec, key)
        
        # VISION TIER: Mistral
        elif spec.provider == ModelProvider.MISTRAL:
            key = self._api_keys.get("mistral")
            if not key:
                raise ValueError("MISTRAL_API_KEY not configured")
            return MistralClient(spec, key)
        
        # ELITE TIER: Google Gemini
        elif spec.provider == ModelProvider.GOOGLE:
            key = self._api_keys.get("google")
            if not key:
                raise ValueError("GOOGLE_API_KEY not configured")
            return GoogleClient(spec, key)
        
        # FALLBACK: OpenAI
        elif spec.provider == ModelProvider.OPENAI:
            key = self._api_keys.get("openai")
            if not key:
                raise ValueError("OPENAI_API_KEY not configured")
            return OpenAIClient(spec, key)
        
        # LEGACY: Anthropic
        elif spec.provider == ModelProvider.ANTHROPIC:
            key = self._api_keys.get("anthropic")
            if not key:
                raise ValueError("ANTHROPIC_API_KEY not configured")
            return AnthropicClient(spec, key)
        
        # LEGACY: Groq
        elif spec.provider == ModelProvider.GROQ:
            key = self._api_keys.get("groq")
            if not key:
                raise ValueError("GROQ_API_KEY not configured")
            return GroqClient(spec, key)
        
        # NATIVE: Python only
        elif spec.provider == ModelProvider.NATIVE:
            return NativeClient(spec)
        
        else:
            raise ValueError(f"Unknown provider: {spec.provider}")
    
    def get_client(
        self,
        agent: AgentType,
        task: TaskComplexity,
        use_fallback: bool = True,
    ) -> BaseLLMClient:
        """
        Get an LLM client for the specified agent and task.
        
        Args:
            agent: Agent type (PROCTOR, ARBITER)
            task: Task complexity level
            use_fallback: Try fallback models if primary unavailable
            
        Returns:
            Configured LLM client
            
        Raises:
            ValueError: If no suitable model available
        """
        model_name = self.get_model_for_task(agent, task)
        
        # Check cache
        if model_name in self._clients:
            return self._clients[model_name]
        
        # Try primary model
        try:
            client = self._create_client(model_name)
            self._clients[model_name] = client
            
            self.logger.info(
                "client_created",
                agent=agent,
                task=task,
                model=model_name,
                provider=MODEL_REGISTRY[model_name].provider,
            )
            
            return client
            
        except ValueError as e:
            if not use_fallback:
                raise
            
            # Try fallback chain
            fallbacks = FALLBACK_CHAIN.get(model_name, [])
            
            for fallback in fallbacks:
                try:
                    client = self._create_client(fallback)
                    self._clients[fallback] = client
                    
                    self.logger.warning(
                        "using_fallback_model",
                        primary=model_name,
                        fallback=fallback,
                        reason=str(e),
                    )
                    
                    return client
                except ValueError:
                    continue
            
            raise ValueError(
                f"No available model for {agent}/{task}. "
                f"Primary: {model_name}, Fallbacks: {fallbacks}"
            )
    
    def get_spec(self, model_name: str) -> ModelSpec:
        """Get model specification."""
        return MODEL_REGISTRY[model_name]
    
    def estimate_cost(
        self,
        model_name: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Estimate cost in USD for a given request."""
        spec = MODEL_REGISTRY[model_name]
        input_cost = (input_tokens / 1000) * spec.cost_per_1k_input
        output_cost = (output_tokens / 1000) * spec.cost_per_1k_output
        return input_cost + output_cost
    
    def is_native_task(self, agent: AgentType, task: TaskComplexity) -> bool:
        """Check if task should use native Python (no LLM)."""
        model = self.get_model_for_task(agent, task)
        return MODEL_REGISTRY[model].provider == ModelProvider.NATIVE


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def get_router() -> ModelRouter:
    """Get the singleton ModelRouter instance."""
    return ModelRouter()


def get_proctor_vision_client() -> BaseLLMClient:
    """Get client for PROCTOR vision/OCR tasks (Claude Sonnet)."""
    return get_router().get_client(AgentType.PROCTOR, TaskComplexity.VISION)


def get_proctor_extraction_client() -> BaseLLMClient:
    """Get client for PROCTOR extraction tasks (GPT-4o-mini)."""
    return get_router().get_client(AgentType.PROCTOR, TaskComplexity.LOW)


def get_arbiter_fuzzy_client() -> BaseLLMClient:
    """Get client for ARBITER fuzzy matching (Groq LLaMA)."""
    return get_router().get_client(AgentType.ARBITER, TaskComplexity.FUZZY)
