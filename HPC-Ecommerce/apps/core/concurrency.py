"""
Requirement #2 -- Resource Management & Capacity Control.

We must bound the number of operations the system runs in parallel so that a
burst of traffic does not exhaust resources (a crash) -- while not throttling so
hard that responsiveness suffers.

There are two layers of capacity control in this project:

  1. Infrastructure level (declared in docker-compose.yml):
       * gunicorn `--workers 3`     -> max parallel request handlers per server
       * celery   `--concurrency 4` -> max parallel background tasks per worker

  2. Application level (this file): an explicit, in-process bounded semaphore
     that caps how many expensive operations (the checkout) may execute at once
     inside a single worker process. When the limit is reached, additional
     callers wait briefly for a slot; if none frees up in time we *shed load*
     by raising CapacityExceeded (HTTP 503) instead of piling up and crashing.

This is itself a cross-cutting concern, so -- like the performance aspect -- it
is applied with a decorator (`@limit_concurrency`) rather than inlined.
"""

import functools
import threading

# One named semaphore per "resource". Created lazily and cached so that all
# requests served by the same worker process share the same limiter.
_SEMAPHORES = {}
_LOCK = threading.Lock()


class CapacityExceeded(Exception):
    """Raised when no concurrency slot becomes free within the wait timeout."""


def _get_semaphore(resource, max_concurrent):
    with _LOCK:
        sem = _SEMAPHORES.get(resource)
        if sem is None:
            sem = threading.BoundedSemaphore(max_concurrent)
            _SEMAPHORES[resource] = sem
        return sem


def limit_concurrency(resource, max_concurrent, wait_timeout=2.0):
    """
    Allow at most `max_concurrent` simultaneous executions of the wrapped
    callable per process. Wait up to `wait_timeout` seconds for a free slot,
    then raise CapacityExceeded.
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            sem = _get_semaphore(resource, max_concurrent)
            acquired = sem.acquire(timeout=wait_timeout)
            if not acquired:
                raise CapacityExceeded(
                    f"'{resource}' is at capacity ({max_concurrent} concurrent)."
                )
            try:
                return func(*args, **kwargs)
            finally:
                sem.release()

        return wrapper

    return decorator
