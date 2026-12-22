from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.core.logging import configure_logging, request_id_ctx
from app.core.middleware import AccessLogMiddleware, ApiRateLimitMiddleware, RequestIdMiddleware
from app.core.realtime import tracking_hub

logger = logging.getLogger("fleetflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("DEBUG" if settings.debug else "INFO")
    await tracking_hub.startup()
    logger.info("FleetFlow API started", extra={"path": "startup"})
    yield
    await tracking_hub.shutdown()


def create_app() -> FastAPI:
    app = FastAPI(
        title="FleetFlow API",
        version="1.0.0",
        description=(
            "Multi-tenant logistics & fleet management API. "
            "Authentication uses short-lived JWT access tokens and rotating refresh tokens."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(ApiRateLimitMiddleware)
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestIdMiddleware)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(
                {
                    "error": {
                        "code": exc.code,
                        "message": exc.message,
                        "details": exc.details,
                        "request_id": request_id_ctx.get(),
                    }
                }
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=jsonable_encoder(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "Request validation failed",
                        "details": exc.errors(),
                        "request_id": request_id_ctx.get(),
                    }
                }
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": str(exc.detail),
                    "request_id": request_id_ctx.get(),
                }
            },
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An unexpected error occurred. Please contact support with the request id.",
                    "request_id": request_id_ctx.get(),
                }
            },
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/health", tags=["health"])
    def health():
        db_ok = True
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            db_ok = False
        status = "ok" if db_ok else "degraded"
        return {
            "status": status,
            "database": "ok" if db_ok else "unreachable",
            "environment": settings.environment,
            "version": "1.0.0",
        }

    return app


app = create_app()
