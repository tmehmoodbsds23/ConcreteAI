from __future__ import annotations

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.core.config import get_settings
from app.schemas.prediction import (
    ImageDimensions,
    PredictionResponse,
    PredictionResult,
)
from app.services.history_service import create_analysis
from app.services.inference_service import InferenceService, ModelUnavailableError
from app.services.storage_service import ensure_storage_dirs, relative_to_storage, safe_filename, save_bytes
from app.utils.image_utils import ImageValidationError, read_and_preprocess_image

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Prediction"])

ModelSelection = Literal["custom_cnn", "mobilenetv2", "both"]


@router.post(
    "/predict",
    response_model=PredictionResponse,
    summary="Predict concrete crack presence",
    description=(
        "Accepts an image upload and a model selection (`custom_cnn`, `mobilenetv2`, or `both`). "
        "The image is validated, converted to RGB, resized to 224x224, and passed to the selected "
        "model(s) without external normalization (the models contain internal Rescaling layers). "
        "Returns per-model sigmoid probability P(Crack), predicted class (threshold 0.5), confidence, "
        "and inference time in milliseconds."
    ),
    responses={
        400: {"description": "Invalid input (file, format, or model selection)"},
        413: {"description": "Uploaded file is too large"},
        503: {"description": "Requested model is unavailable"},
        500: {"description": "Inference failed"},
    },
)
async def predict(
    request: Request,
    file: UploadFile = File(..., description="Concrete surface image (JPG/JPEG/PNG)"),
    model: ModelSelection = Form(
        "both",
        description="Model to use: 'custom_cnn', 'mobilenetv2', or 'both'",
    ),
) -> PredictionResponse:
    settings = get_settings()
    registry = getattr(request.app.state, "model_registry", None)
    if registry is None:
        raise HTTPException(status_code=503, detail="Model registry is not initialized.")

    # Validate model selection explicitly (FastAPI/Literal handles most cases, but keep message clear).
    allowed = {"custom_cnn", "mobilenetv2", "both"}
    if model not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid model selection '{model}'. Allowed values: custom_cnn, mobilenetv2, both.",
        )

    filename = file.filename or ""
    content_type = file.content_type

    # Read upload with size guard.
    max_bytes = settings.max_upload_bytes
    try:
        file_bytes = await file.read(max_bytes + 1)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to read uploaded file")
        raise HTTPException(status_code=400, detail="Failed to read uploaded file.") from exc
    finally:
        await file.close()

    if len(file_bytes) > max_bytes:
        max_mb = settings.max_upload_mb
        raise HTTPException(
            status_code=413,
            detail=f"File is too large. Maximum allowed size is {max_mb} MB.",
        )

    try:
        image_batch, (orig_w, orig_h) = read_and_preprocess_image(
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
            target_size=(settings.input_width, settings.input_height),
            max_bytes=max_bytes,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error while preprocessing image '%s'", filename)
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.") from exc

    service = InferenceService(registry=registry, settings=settings)

    try:
        # Run CPU-bound inference off the event loop.
        results_raw = await asyncio.to_thread(
            service.predict_selected, selection=model, image_batch=image_batch
        )
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Inference failed for '%s' (model=%s)", filename, model)
        raise HTTPException(status_code=500, detail="Inference failed. See server logs for details.") from exc

    results = [PredictionResult(**r) for r in results_raw]

    # Persist successful analysis history (best-effort; do not break prediction response).
    analysis_id: str | None = None
    try:
        ensure_storage_dirs(settings)
        stored_name = safe_filename(filename, default_ext=".png")
        stored_path = save_bytes(directory=settings.uploads_dir, filename=stored_name, data=file_bytes)
        stored_rel = relative_to_storage(stored_path, settings)
        record = await asyncio.to_thread(
            create_analysis,
            settings,
            filename=filename,
            stored_image_path=stored_rel,
            image_width=orig_w,
            image_height=orig_h,
            selected_model=model,
            results=results_raw,
        )
        analysis_id = str(record.get("id")) if record else None
    except Exception:  # noqa: BLE001
        logger.exception("Failed to persist analysis history for '%s'", filename)

    return PredictionResponse(
        filename=filename,
        image_dimensions=ImageDimensions(width=orig_w, height=orig_h),
        selected_model=model,
        results=results,
        analysis_id=analysis_id,
    )
