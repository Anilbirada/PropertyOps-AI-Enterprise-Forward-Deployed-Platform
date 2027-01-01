"""Pytest module isolation helper for in-memory rate-limit buckets."""
import pytest


@pytest.fixture(scope="module", autouse=True)
def _reset_rate_limit_between_modules():
    from app.main import app

    stack = getattr(app, "middleware_stack", None)
    cur = stack
    while cur is not None:
        if hasattr(cur, "_buckets"):
            cur._buckets.clear()
        cur = getattr(cur, "app", None)
    yield
