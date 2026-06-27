"""
Requirement #10 -- Benchmarking & Bottleneck Analysis.

Measures the response time of the product-list endpoint two ways:

  * BEFORE optimisation : ?nocache=1  -> every request hits PostgreSQL.
  * AFTER  optimisation : cached       -> served from Redis (the fix).

The DB round-trip is the bottleneck; the Redis cache is the optimisation. The
script prints a numeric before/after comparison.

Run on the host while the stack is up (nginx is published on :8080):
    python scripts/benchmark.py
"""

import statistics
import time
import urllib.request

BASE = "http://localhost:8080"
REQUESTS = 200


def time_endpoint(url):
    timings = []
    for _ in range(REQUESTS):
        start = time.perf_counter()
        with urllib.request.urlopen(url) as resp:
            resp.read()
        timings.append((time.perf_counter() - start) * 1000.0)
    return timings


def summarise(label, timings):
    avg = statistics.mean(timings)
    p95 = sorted(timings)[int(len(timings) * 0.95) - 1]
    print(
        f"{label:<28} avg={avg:7.2f} ms  "
        f"min={min(timings):7.2f}  max={max(timings):7.2f}  p95={p95:7.2f}"
    )
    return avg


def main():
    print(f"Benchmarking {REQUESTS} requests/endpoint against {BASE}\n")

    # Warm the cache so the 'after' run measures steady-state cache hits.
    urllib.request.urlopen(f"{BASE}/api/catalog/products/").read()

    before = time_endpoint(f"{BASE}/api/catalog/products/?nocache=1")  # DB
    after = time_endpoint(f"{BASE}/api/catalog/products/")             # Redis

    print()
    avg_before = summarise("BEFORE (DB, no cache)", before)
    avg_after = summarise("AFTER  (Redis cache)", after)

    improvement = (avg_before - avg_after) / avg_before * 100 if avg_before else 0
    speedup = avg_before / avg_after if avg_after else 0
    print(
        f"\nBottleneck: direct PostgreSQL query on every read.\n"
        f"Fix:        Redis cache-aside layer (requirement #6).\n"
        f"Result:     {improvement:.1f}% faster  (~{speedup:.1f}x speedup)\n"
    )


if __name__ == "__main__":
    main()
