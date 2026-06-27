from django.http import JsonResponse


def health(request):
    """Liveness endpoint used by the nginx load-balancer demo / health checks."""
    return JsonResponse({"status": "ok"})
