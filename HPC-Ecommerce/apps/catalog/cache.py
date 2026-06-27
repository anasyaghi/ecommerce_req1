"""
Requirement #6 -- Distributed Caching (Redis).

Cache-aside helpers for the catalog. The most frequently requested data (the
product catalogue) is served from Redis so we avoid hitting PostgreSQL on every
read. Whenever stock changes (a checkout), the affected cache entries are
invalidated.

Consistency model: this is cache-aside, i.e. *eventually consistent*. The
authoritative stock always lives in PostgreSQL and is protected by locking +
transactions (so checkout never oversells). A read response, however, may show a
slightly stale stock for at most CACHE_TTL seconds in the rare case where a
cache-miss read repopulates the entry at the same instant a checkout invalidates
it. The short TTL bounds that window. We accept this trade-off because the cache
exists to cut read load, not to be the source of truth.
"""

from django.core.cache import cache

PRODUCT_LIST_KEY = "catalog:product_list"
PRODUCT_DETAIL_KEY = "catalog:product:{id}"
CACHE_TTL = 60  # seconds


def invalidate_product(product_id):
    """Drop the cached list and the cached detail for one product."""
    cache.delete(PRODUCT_LIST_KEY)
    cache.delete(PRODUCT_DETAIL_KEY.format(id=product_id))
