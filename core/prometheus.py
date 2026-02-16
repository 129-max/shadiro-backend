import time

from fastapi import Request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response


REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path"],
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

ERROR_COUNT = Counter(
    "http_errors_total",
    "Total HTTP error responses",
    ["method", "path", "status_class"],
)


def _resolve_route_path(request: Request) -> str:
    route = request.scope.get("route")
    if route is not None and getattr(route, "path", None):
        return route.path
    return request.url.path


class PrometheusMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started_at = time.perf_counter()
        response = None
        method = request.method

        try:
            response = await call_next(request)
            return response
        finally:
            elapsed = time.perf_counter() - started_at
            path = _resolve_route_path(request)
            REQUEST_COUNT.labels(method=method, path=path).inc()
            REQUEST_LATENCY.labels(method=method, path=path).observe(elapsed)

            status_code = getattr(response, "status_code", 500)
            if status_code >= 400:
                status_class = "4xx" if 400 <= status_code < 500 else "5xx"
                ERROR_COUNT.labels(
                    method=method,
                    path=path,
                    status_class=status_class,
                ).inc()


def metrics_response() -> Response:
    payload = generate_latest()
    return Response(content=payload, media_type=CONTENT_TYPE_LATEST)
