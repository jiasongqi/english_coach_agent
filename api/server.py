"""FastAPI server — REST API + WebSocket for the English Coach frontend.

Usage:
    python -m api.server              # default :8000
    python -m api.server --port 3000  # custom port
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.middleware.base import BaseHTTPMiddleware
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Ensure dotenv loads before any submodule imports agents
import config  # noqa: F401, E402

from config import settings, validate_settings
from api.logging_config import new_request_id, request_id_var, setup_logging
from api.metrics_registry import metrics
from api.rate_limit import rest_limiter
from api.routes.auth import router as auth_router
from api.routes.scene import router as scene_router
from api.routes.progress import router as progress_router
from api.routes.user import router as user_router
from api.routes.daily_tasks import router as daily_tasks_router
from api.routes.streak import router as streak_router
from api.routes.xp import router as xp_router
from api.routes.achievements import router as achievements_router
from api.routes.mistake_book import router as mistake_book_router
from api.routes.metrics import router as metrics_router
from api.routes.dictionary import router as dictionary_router
from api.ws_handler import handle_practice_ws, manager as ws_manager
from tools.validation import ValidationError

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup validation and graceful shutdown hook."""
    validate_settings(settings)
    os.makedirs(settings.memory_root, exist_ok=True)
    logger.info(
        "English Coach API starting (env=%s, auth=%s)",
        settings.env,
        settings.auth_required,
    )
    yield
    logger.info("Shutting down — %d active WS sessions", ws_manager.active_count)


app = FastAPI(
    title="English Coach API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With", "X-User-Id"],
)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach request ID and enforce REST rate limiting."""

    async def dispatch(self, request: Request, call_next):
        rid = new_request_id()
        request_id_var.set(rid)

        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            client = request.client.host if request.client else "unknown"
            key = f"rest:{client}:{request.url.path}"
            if not rest_limiter.is_allowed(key):
                metrics.inc("http_rate_limited_total")
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please slow down."},
                )

        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        metrics.inc("http_requests_total")
        return response


app.add_middleware(RequestContextMiddleware)

# REST routes
app.include_router(auth_router)
app.include_router(scene_router)
app.include_router(progress_router)
app.include_router(user_router)
app.include_router(daily_tasks_router)
app.include_router(streak_router)
app.include_router(xp_router)
app.include_router(achievements_router)
app.include_router(mistake_book_router)
app.include_router(metrics_router)
app.include_router(dictionary_router)


@app.websocket("/ws/practice")
async def ws_practice(websocket: WebSocket):
    await handle_practice_ws(websocket)


@app.get("/api/health")
def health():
    """Liveness probe — process is running."""
    return {"status": "ok", "version": "2.0.0"}


@app.get("/api/health/ready")
def health_ready():
    """Readiness probe — dependencies are usable."""
    checks = {"memory_writable": False, "config_valid": True}

    try:
        test_dir = os.path.join(settings.memory_root, ".health_check")
        os.makedirs(test_dir, exist_ok=True)
        test_file = os.path.join(test_dir, "probe")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(test_file)
        checks["memory_writable"] = True
    except OSError as e:
        logger.warning("Readiness check failed: %s", e)

    if settings.is_production and not settings.skip_api_key_check and not settings.xiaomi_api_key:
        checks["llm_configured"] = False
    else:
        checks["llm_configured"] = True

    all_ok = all(checks.values())
    status_code = 200 if all_ok else 503
    return JSONResponse(
        status_code=status_code,
        content={"status": "ready" if all_ok else "degraded", "checks": checks},
    )


@app.get("/metrics")
def prometheus_metrics():
    """Prometheus-compatible metrics endpoint."""
    metrics.set_gauge("ws_active_sessions", ws_manager.active_count)
    return PlainTextResponse(
        metrics.render_prometheus(),
        media_type="text/plain; version=0.0.4",
    )


@app.exception_handler(ValidationError)
async def validation_error_handler(request: Request, exc: ValidationError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    metrics.inc("http_errors_total")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again later."},
    )


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="English Coach API Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()

    logger.info("Starting English Coach API on %s:%d", args.host, args.port)
    uvicorn.run(app, host=args.host, port=args.port)
