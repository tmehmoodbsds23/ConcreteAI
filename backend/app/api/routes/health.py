from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.schemas.prediction import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Returns application status, backend version, and model loading status.",
)
def health_check(request: Request) -> HealthResponse:
    settings = get_settings()
    registry = getattr(request.app.state, "model_registry", None)

    if registry is None:
        model_status = {k: "unavailable" for k in settings.model_paths}
        models_loaded = False
    else:
        model_status = registry.status_summary()
        models_loaded = registry.is_ready()

    status = "ok" if models_loaded else "degraded"
    return HealthResponse(
        status=status,
        app_name=settings.app_name,
        version=settings.app_version,
        models_loaded=models_loaded,
        model_status=model_status,
    )
