"""
PropertyOps AI — Production Load & Concurrency Benchmark Script.
Executes real concurrent HTTP requests against the FastAPI application and reports
measured throughput (req/s), p50, p95, p99 latency, and error rate.
"""
import concurrent.futures
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient
from app.main import app


def run_load_test(total_requests: int = 80, concurrency: int = 8) -> dict:
    latencies_ms: list[float] = []
    errors = 0

    with TestClient(app) as client:
        endpoints = [
            "/api/v1/health",
            "/api/v1/health/live",
            "/api/v1/health/ready",
            "/api/v1/health/dependencies",
            "/metrics",
        ]

        def _hit(idx: int) -> tuple[int, float]:
            path = endpoints[idx % len(endpoints)]
            t0 = time.perf_counter()
            r = client.get(path)
            return r.status_code, (time.perf_counter() - t0) * 1000.0

        t_start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            for code, ms in pool.map(_hit, range(total_requests)):
                latencies_ms.append(ms)
                if code >= 500:
                    errors += 1
        elapsed_s = max(0.001, time.perf_counter() - t_start)

    latencies_ms.sort()
    p50 = round(statistics.median(latencies_ms), 2)
    p95 = round(latencies_ms[int(len(latencies_ms) * 0.95) - 1], 2)
    p99 = round(latencies_ms[int(len(latencies_ms) * 0.99) - 1], 2)
    rps = round(total_requests / elapsed_s, 2)

    return {
        "total_requests": total_requests,
        "concurrency": concurrency,
        "elapsed_seconds": round(elapsed_s, 3),
        "throughput_rps": rps,
        "error_count_5xx": errors,
        "error_rate_pct": round((errors / total_requests) * 100.0, 2),
        "latency_ms": {
            "min": round(min(latencies_ms), 2),
            "p50": p50,
            "p95": p95,
            "p99": p99,
            "max": round(max(latencies_ms), 2),
        },
    }


if __name__ == "__main__":
    print(json.dumps(run_load_test(), indent=2))
