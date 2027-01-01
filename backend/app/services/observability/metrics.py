"""
OpenTelemetry-style Request Instrumentation & Prometheus Metrics Exposition.
Collects real live API request counts, latency, HTTP status codes, error rates,
LLM tokens, and estimated costs across the application.
"""
import threading
import time
import uuid
from collections import defaultdict
from typing import Dict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class MetricsRegistry:
    """Thread-safe live metrics collector exporting standard Prometheus 0.0.4 text format."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.http_requests_total: Dict[tuple[str, str, int], int] = defaultdict(int)
        self.http_errors_total: int = 0
        self.http_latency_ms_sum: float = 0.0
        self.http_latency_ms_count: int = 0
        self.llm_requests_total: int = 0
        self.llm_tokens_input_total: int = 0
        self.llm_tokens_output_total: int = 0
        self.llm_estimated_cost_usd_total: float = 0.0
        self.rag_retrievals_total: int = 0
        self.workflow_executions_total: int = 0

    def record_http(self, method: str, path: str, status_code: int, latency_ms: float) -> None:
        norm_path = path.split("?")[0]
        with self._lock:
            self.http_requests_total[(method, norm_path, status_code)] += 1
            if status_code >= 500:
                self.http_errors_total += 1
            self.http_latency_ms_sum += latency_ms
            self.http_latency_ms_count += 1

    def record_llm(self, input_tokens: int, output_tokens: int, estimated_cost_usd: float) -> None:
        with self._lock:
            self.llm_requests_total += 1
            self.llm_tokens_input_total += max(0, input_tokens)
            self.llm_tokens_output_total += max(0, output_tokens)
            self.llm_estimated_cost_usd_total += max(0.0, estimated_cost_usd)

    def snapshot(self) -> dict:
        with self._lock:
            total = self.http_latency_ms_count
            avg_lat = round(self.http_latency_ms_sum / total, 2) if total else 0.0
            err_rate = round((self.http_errors_total / total) * 100.0, 2) if total else 0.0
            status_counts: Dict[str, int] = defaultdict(int)
            for (_m, _p, sc), cnt in self.http_requests_total.items():
                status_counts[f"{sc // 100}xx"] += cnt
            return {
                "uptime_seconds": int(time.time() - self.started_at),
                "total_api_requests": total,
                "server_error_count": self.http_errors_total,
                "error_rate_pct": err_rate,
                "avg_api_latency_ms": avg_lat,
                "status_code_buckets": dict(status_counts),
                "llm_requests_total": self.llm_requests_total,
                "llm_tokens_input_total": self.llm_tokens_input_total,
                "llm_tokens_output_total": self.llm_tokens_output_total,
                "llm_estimated_cost_usd_total": round(self.llm_estimated_cost_usd_total, 6),
            }

    def to_prometheus_text(self) -> str:
        lines = [
            "# HELP propertyops_http_requests_total Total HTTP requests handled by PropertyOps AI",
            "# TYPE propertyops_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, sc), cnt in sorted(self.http_requests_total.items()):
                safe_path = path.replace('"', "")
                lines.append(
                    f'propertyops_http_requests_total{{method="{method}",path="{safe_path}",status="{sc}"}} {cnt}'
                )
            lines.extend([
                "# HELP propertyops_http_errors_total Total HTTP 5xx server errors",
                "# TYPE propertyops_http_errors_total counter",
                f"propertyops_http_errors_total {self.http_errors_total}",
                "# HELP propertyops_http_request_duration_ms_sum Total HTTP request duration in milliseconds",
                "# TYPE propertyops_http_request_duration_ms_sum counter",
                f"propertyops_http_request_duration_ms_sum {round(self.http_latency_ms_sum, 3)}",
                "# HELP propertyops_http_request_duration_ms_count Count of timed HTTP requests",
                "# TYPE propertyops_http_request_duration_ms_count counter",
                f"propertyops_http_request_duration_ms_count {self.http_latency_ms_count}",
                "# HELP propertyops_llm_requests_total Total LLM calls observed",
                "# TYPE propertyops_llm_requests_total counter",
                f"propertyops_llm_requests_total {self.llm_requests_total}",
                "# HELP propertyops_llm_tokens_total Total LLM tokens consumed by direction",
                "# TYPE propertyops_llm_tokens_total counter",
                f'propertyops_llm_tokens_total{{direction="input"}} {self.llm_tokens_input_total}',
                f'propertyops_llm_tokens_total{{direction="output"}} {self.llm_tokens_output_total}',
                "# HELP propertyops_llm_estimated_cost_usd_total Estimated cumulative AI cost in USD",
                "# TYPE propertyops_llm_estimated_cost_usd_total counter",
                f"propertyops_llm_estimated_cost_usd_total {round(self.llm_estimated_cost_usd_total, 6)}",
            ])
        return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()


class TelemetryMiddleware(BaseHTTPMiddleware):
    """Attaches W3C/correlation X-Trace-ID and records real API latency & status metrics."""

    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("X-Trace-ID") or request.headers.get("X-Request-ID") or f"tr-{uuid.uuid4().hex[:16]}"
        request.state.trace_id = trace_id
        t0 = time.perf_counter()
        response = await call_next(request)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        metrics_registry.record_http(request.method, request.url.path, response.status_code, latency_ms)
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Response-Time-Ms"] = str(round(latency_ms, 2))
        return response
