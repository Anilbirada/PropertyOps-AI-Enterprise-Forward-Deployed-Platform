"""
Configurable Multi-Provider LLM Layer (OpenAI, Google Gemini, Anthropic Claude, Local Enterprise).
- Environment-based credentials only (never hardcoded)
- Retries, timeouts, token counting, cost estimation, and availability checks
- Never silently switches to an unauthorized external provider on error
"""
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from ...core.config import get_settings

settings = get_settings()

# Per-1M token USD pricing table (input, output)
MODEL_PRICING_PER_1M: Dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 5.00),
    "claude-3-5-sonnet": (3.00, 15.00),
    "claude-3-5-haiku": (0.80, 4.00),
    "propertyops-grounded-v1": (0.0, 0.0),
}


class LLMProviderError(RuntimeError):
    """Raised when a configured external LLM provider fails or times out."""


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    latency_ms: int


def estimate_tokens(text: str) -> int:
    return max(1, int(len((text or "").split()) * 1.3))


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(model, (0.0, 0.0))
    cost = ((prompt_tokens / 1_000_000.0) * in_rate) + ((completion_tokens / 1_000_000.0) * out_rate)
    return round(cost, 6)


def check_provider_availability() -> Dict[str, Any]:
    return {
        "active_provider": settings.LLM_PROVIDER,
        "active_model": settings.LLM_MODEL,
        "providers": {
            "local_enterprise": {"available": True, "configured": True, "model": "propertyops-grounded-v1"},
            "openai": {"available": bool(settings.OPENAI_API_KEY), "configured": bool(settings.OPENAI_API_KEY), "default_model": "gpt-4o-mini"},
            "gemini": {"available": bool(settings.GEMINI_API_KEY), "configured": bool(settings.GEMINI_API_KEY), "default_model": "gemini-2.5-flash"},
            "anthropic": {"available": bool(settings.ANTHROPIC_API_KEY), "configured": bool(settings.ANTHROPIC_API_KEY), "default_model": "claude-3-5-sonnet"},
        },
    }


class LLMProviderClient:
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[int] = None,
        max_retries: Optional[int] = None,
    ):
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.model = model or settings.LLM_MODEL
        self.timeout_seconds = timeout_seconds if timeout_seconds is not None else settings.LLM_TIMEOUT_SECONDS
        self.max_retries = max_retries if max_retries is not None else settings.LLM_MAX_RETRIES

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        grounded_synthesis: str,
    ) -> LLMResult:
        """
        Generates a response using the configured provider.
        - If provider == 'local_enterprise', returns the grounded deterministic synthesis.
        - If provider is 'openai', 'gemini', or 'anthropic', invokes that provider with retry & timeout.
          Never silently switches to a different external provider if credentials are missing or call fails.
        """
        start = time.perf_counter()

        if self.provider == "local_enterprise":
            pt = estimate_tokens(system_prompt + " " + user_prompt)
            ct = estimate_tokens(grounded_synthesis)
            return LLMResult(
                text=grounded_synthesis,
                provider=self.provider,
                model=self.model,
                prompt_tokens=pt,
                completion_tokens=ct,
                total_tokens=pt + ct,
                estimated_cost_usd=estimate_cost(self.model, pt, ct),
                latency_ms=max(1, int((time.perf_counter() - start) * 1000)),
            )

        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                if self.provider == "openai":
                    return self._call_openai(system_prompt, user_prompt, start)
                if self.provider == "gemini":
                    return self._call_gemini(system_prompt, user_prompt, start)
                if self.provider == "anthropic":
                    return self._call_anthropic(system_prompt, user_prompt, start)
                raise LLMProviderError(f"Unsupported LLM provider: {self.provider}")
            except LLMProviderError:
                raise
            except Exception as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(0.15 * (attempt + 1))

        raise LLMProviderError(f"LLM provider '{self.provider}' failed after retries: {last_err}")

    def _call_openai(self, system_prompt: str, user_prompt: str, start: float) -> LLMResult:
        if not settings.OPENAI_API_KEY:
            raise LLMProviderError("OpenAI provider selected but OPENAI_API_KEY is not configured.")
        import httpx

        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": self.model,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=self.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        pt = int(usage.get("prompt_tokens", estimate_tokens(system_prompt + user_prompt)))
        ct = int(usage.get("completion_tokens", estimate_tokens(text)))
        return LLMResult(
            text=text,
            provider="openai",
            model=self.model,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=pt + ct,
            estimated_cost_usd=estimate_cost(self.model, pt, ct),
            latency_ms=max(1, int((time.perf_counter() - start) * 1000)),
        )

    def _call_gemini(self, system_prompt: str, user_prompt: str, start: float) -> LLMResult:
        if not settings.GEMINI_API_KEY:
            raise LLMProviderError("Gemini provider selected but GEMINI_API_KEY is not configured.")
        import httpx

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={settings.GEMINI_API_KEY}"
        resp = httpx.post(
            url,
            json={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
            },
            timeout=self.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        pt = estimate_tokens(system_prompt + user_prompt)
        ct = estimate_tokens(text)
        return LLMResult(
            text=text,
            provider="gemini",
            model=self.model,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=pt + ct,
            estimated_cost_usd=estimate_cost(self.model, pt, ct),
            latency_ms=max(1, int((time.perf_counter() - start) * 1000)),
        )

    def _call_anthropic(self, system_prompt: str, user_prompt: str, start: float) -> LLMResult:
        if not settings.ANTHROPIC_API_KEY:
            raise LLMProviderError("Anthropic provider selected but ANTHROPIC_API_KEY is not configured.")
        import httpx

        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": self.model,
                "max_tokens": 1024,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=self.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["content"][0]["text"]
        usage = data.get("usage", {})
        pt = int(usage.get("input_tokens", estimate_tokens(system_prompt + user_prompt)))
        ct = int(usage.get("output_tokens", estimate_tokens(text)))
        return LLMResult(
            text=text,
            provider="anthropic",
            model=self.model,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=pt + ct,
            estimated_cost_usd=estimate_cost(self.model, pt, ct),
            latency_ms=max(1, int((time.perf_counter() - start) * 1000)),
        )
