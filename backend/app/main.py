from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import gradcam, health, history, metrics, models, predict
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.history_service import init_db
from app.services.model_registry import ModelRegistry
from app.services.storage_service import ensure_storage_dirs

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: load models once at startup."""
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)

    try:
        ensure_storage_dirs(settings)
        init_db(settings)
        logger.info("History storage initialized (db=%s)", settings.history_db_path)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to initialize history storage")

    registry = ModelRegistry(settings)
    try:
        registry.load_all()
    except Exception:  # noqa: BLE001
        # Log clearly but keep app alive so /health and /models can report the issue.
        logger.exception("Model registry initialization failed")

    app.state.model_registry = registry
    app.state.settings = settings

    yield

    # No explicit teardown required for Keras models.
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "ConcreteAI backend for concrete crack detection. "
            "Provides health, model metadata, evaluation metrics, and image prediction endpoints "
            "backed by two pre-trained Keras models (Custom CNN and MobileNetV2)."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS
    origins = settings.cors_origin_list
    allow_credentials = origins != ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(health.router, prefix="/api")
    app.include_router(models.router, prefix="/api")
    app.include_router(metrics.router, prefix="/api")
    app.include_router(predict.router, prefix="/api")
    app.include_router(gradcam.router, prefix="/api")
    app.include_router(history.router, prefix="/api")

    # Exception handlers: do not leak internal stack traces.
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):  # noqa: ANN202
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):  # noqa: ANN202
        # Return a concise, user-safe validation message.
        messages = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", []) if p != "body")
            msg = err.get("msg", "Invalid value")
            messages.append(f"{loc}: {msg}" if loc else msg)
        detail = "; ".join(messages) if messages else "Invalid request."
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):  # noqa: ANN202
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    return app


app = create_app()
