"""
Phase 11 Reliability & Resilience Utilities:
- Thread-safe Circuit Breaker (closed -> open -> half_open) for AI providers & external connectors.
- Retry with bounded exponential backoff.
Never bypasses authentication, RBAC, or tenant-isolation checks during recovery.
"""
import threading
import time
from typing import Any, Callable, Dict


class CircuitBreakerOpenError(RuntimeError):
    """Raised when a circuit breaker is open to protect downstream services."""


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 3, recovery_timeout_s: float = 30.0) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_s = recovery_timeout_s
        self._lock = threading.Lock()
        self.state = "closed"  # closed | open | half_open
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_at: float = 0.0

    def allow_request(self) -> bool:
        with self._lock:
            if self.state == "closed":
                return True
            if self.state == "open":
                if (time.monotonic() - self.last_failure_at) >= self.recovery_timeout_s:
                    self.state = "half_open"
                    return True
                return False
            return True  # half_open

    def record_success(self) -> None:
        with self._lock:
            self.success_count += 1
            self.failure_count = 0
            self.state = "closed"

    def record_failure(self) -> None:
        with self._lock:
            self.failure_count += 1
            self.last_failure_at = time.monotonic()
            if self.failure_count >= self.failure_threshold:
                self.state = "open"

    def reset(self) -> None:
        with self._lock:
            self.state = "closed"
            self.failure_count = 0

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "name": self.name,
                "state": self.state,
                "failure_count": self.failure_count,
                "success_count": self.success_count,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout_s": self.recovery_timeout_s,
            }


_BREAKERS: Dict[str, CircuitBreaker] = {
    "llm_openai": CircuitBreaker("llm_openai"),
    "llm_gemini": CircuitBreaker("llm_gemini"),
    "llm_anthropic": CircuitBreaker("llm_anthropic"),
    "integration_erp": CircuitBreaker("integration_erp"),
    "integration_email": CircuitBreaker("integration_email"),
    "integration_whatsapp": CircuitBreaker("integration_whatsapp"),
}


def get_breaker(name: str) -> CircuitBreaker:
    if name not in _BREAKERS:
        _BREAKERS[name] = CircuitBreaker(name)
    return _BREAKERS[name]


def list_breaker_snapshots() -> list[Dict[str, Any]]:
    return [b.snapshot() for b in _BREAKERS.values()]


def call_with_resilience(
    breaker_name: str,
    fn: Callable[[], Any],
    max_retries: int = 2,
    base_delay_s: float = 0.05,
) -> Any:
    breaker = get_breaker(breaker_name)
    if not breaker.allow_request():
        raise CircuitBreakerOpenError(f"Circuit breaker '{breaker_name}' is open; degrading gracefully.")

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            result = fn()
            breaker.record_success()
            return result
        except Exception as exc:
            last_exc = exc
            breaker.record_failure()
            if attempt < max_retries:
                time.sleep(base_delay_s * (2 ** attempt))
    assert last_exc is not None
    raise last_exc
