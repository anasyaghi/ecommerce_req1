"""
Cross-cutting HTTP-level aspects.

ServerIdentityMiddleware does two things on every response:

  * Requirement #5 (Load Distribution): adds an "X-Served-By" header naming the
    application server (web1 / web2) that handled the request. Hitting the nginx
    load balancer repeatedly and watching this header alternate is the proof
    that requests are distributed across both servers.

  * AOP at the request boundary: adds "X-Response-Time-ms" measuring how long
    the whole request took -- the same performance-monitoring concern as
    apps/core/aop.py, applied to every HTTP request at once.
"""

import os
import time


class ServerIdentityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        # SERVER_NAME is injected per-container in docker-compose.yml.
        self.server_name = os.environ.get("SERVER_NAME", "local")

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        response["X-Served-By"] = self.server_name
        response["X-Response-Time-ms"] = f"{elapsed_ms:.2f}"
        return response
