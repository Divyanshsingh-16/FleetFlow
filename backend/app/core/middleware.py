from __future__ import annotations

import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import request_id_ctx
from app.core.rate_limit import rate_limiter

logger = logging.getLogger("fleetflow.request")


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_ctx.set(request_id)
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        duration = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "%s %s -> %s (%sms)",
            request.method,
            request.url.path,
            response.status_code,
            duration,
            extra={"method": request.method, "path": request.url.path, "status_code": response.status_code, "duration_ms": duration},
        )
        return response


class ApiRateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api/v1") and request.method != "OPTIONS":
            from app.core.config import settings

            forwarded = request.headers.get("x-forwarded-for")
            ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
            try:
                rate_limiter.check(f"api:{ip}", settings.api_rate_limit_per_minute)
            except Exception as exc:
                from app.core.exceptions import RateLimitError

                if isinstance(exc, RateLimitError):
                    from fastapi.responses import JSONResponse

                    return JSONResponse(
                        status_code=429,
                        content={"error": {"code": "rate_limited", "message": str(exc), "request_id": request_id_ctx.get()}},
                    )
                raise
        return await call_next(request)
