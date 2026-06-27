"""
Catalog read API.

Requirement #6 (Distributed Caching) is demonstrated here with a cache-aside
pattern: look in Redis first; on a miss, query PostgreSQL and store the result.
Pass ?nocache=1 to bypass Redis -- the benchmark (#10) uses this to compare the
cached path against the raw-database path.

The AOP `@measure` aspect (apps/core/aop.py) wraps the read functions so their
timings are logged and aggregated for BENCHMARK_REPORT.md.
"""

from django.core.cache import cache
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.core.aop import get_stats, measure

from .cache import CACHE_TTL, PRODUCT_DETAIL_KEY, PRODUCT_LIST_KEY
from .models import Product
from .serializers import ProductSerializer


@measure("catalog.product_list.db")
def _product_list_from_db():
    return ProductSerializer(Product.objects.all().order_by("id"), many=True).data


@measure("catalog.product_list")
def _get_product_list(use_cache):
    if use_cache:
        data = cache.get(PRODUCT_LIST_KEY)
        if data is not None:
            return data, "HIT"
    data = _product_list_from_db()
    if use_cache:
        cache.set(PRODUCT_LIST_KEY, data, CACHE_TTL)
    return data, "MISS"


@api_view(["GET"])
def product_list(request):
    use_cache = request.query_params.get("nocache") != "1"
    data, cache_status = _get_product_list(use_cache)
    response = Response(data)
    response["X-Cache"] = cache_status if use_cache else "BYPASS"
    return response


@api_view(["GET"])
def product_detail(request, pk):
    use_cache = request.query_params.get("nocache") != "1"
    key = PRODUCT_DETAIL_KEY.format(id=pk)
    cache_status = "BYPASS"

    if use_cache:
        data = cache.get(key)
        cache_status = "HIT" if data is not None else "MISS"
    else:
        data = None

    if data is None:
        product = Product.objects.filter(pk=pk).first()
        if product is None:
            return Response({"detail": "Not found."}, status=404)
        data = ProductSerializer(product).data
        if use_cache:
            cache.set(key, data, CACHE_TTL)

    response = Response(data)
    response["X-Cache"] = cache_status
    return response


@api_view(["GET"])
def perf_stats(request):
    """
    Requirement #10 (Benchmarking): live snapshot of the per-operation timings
    collected by the AOP performance aspect (count / avg_ms / max_ms).
    """
    return Response(get_stats())
