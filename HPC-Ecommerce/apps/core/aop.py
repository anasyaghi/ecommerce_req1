"""
Aspect-Oriented Programming (AOP) -- performance-monitoring aspect.

Requirement (a) in the project notes asks us to apply the AOP concept for
performance monitoring. "Performance measurement" is a classic *cross-cutting
concern*: it has nothing to do with business logic, yet we want it around many
different functions (product listing, checkout, batch job ...).

Instead of copy-pasting `start = time(); ...; log(time()-start)` into every
function (which would scatter the concern everywhere), we isolate it once here
as an "around advice" and weave it into any target with the `@measure`
decorator. The business functions stay clean; the timing concern lives in one
place. The middleware in middleware.py is the same idea applied at the
HTTP-request level.

Every measurement is written to the "performance" logger, so the timings show
up in `docker compose logs`.
"""

import functools
import logging
import threading
import time

logger = logging.getLogger("performance")

# In-memory rolling statistics, used by the /api/catalog benchmark endpoint and
# by BENCHMARK_REPORT.md to compare timings before/after optimisation.
# Threaded gunicorn workers call _record concurrently, so the read-modify-write
# below is guarded by a lock (a synchronization point) to avoid lost updates.
_STATS = {}
_STATS_LOCK = threading.Lock()


def _record(name, elapsed_ms):
    with _STATS_LOCK:  # >>> SYNC POINT: protects the shared stats dict
        bucket = _STATS.setdefault(name, {"count": 0, "total_ms": 0.0, "max_ms": 0.0})
        bucket["count"] += 1
        bucket["total_ms"] += elapsed_ms
        bucket["max_ms"] = max(bucket["max_ms"], elapsed_ms)


def get_stats():
    """Return a snapshot of {operation: {count, avg_ms, max_ms}}."""
    snapshot = {}
    with _STATS_LOCK:  # >>> SYNC POINT: consistent snapshot of the stats dict
        for name, b in _STATS.items():
            snapshot[name] = {
                "count": b["count"],
                "avg_ms": round(b["total_ms"] / b["count"], 2) if b["count"] else 0.0,
                "max_ms": round(b["max_ms"], 2),
            }
    return snapshot


def measure(name=None):
    """
    AOP "around advice": time the wrapped callable and log/record the result.

    Usage:
        @measure("catalog.product_list")
        def product_list(...):
            ...
    """

    def decorator(func):
        op_name = name or f"{func.__module__}.{func.__name__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                _record(op_name, elapsed_ms)
                logger.info("%s took %.2f ms", op_name, elapsed_ms)

        return wrapper

    return decorator
