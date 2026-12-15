from __future__ import annotations

import asyncio
import base64
import logging
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.core.config import get_settings
from app.schemas.gradcam import GradCAMResponse
from app.services.gradcam_service import GradCAMError, compute_gradcam
from app.services.history_service import attach_gradcam, get_analysis
from app.services.storage_service import ensure_storage_dirs, relative_to_storage, safe_filename, save_bytes
from app.utils.image_utils import ImageValidationError, read_and_preprocess_image_with_original

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Explainability"])

GradCAMModelSelection = Literal["custom_cnn", "mobilenetv2"]


@router.post(
    "/gradcam",
    response_model=GradCAMResponse,
    summary="Generate Grad-CAM explanation for a concrete image",
    description=(
        "Accepts an image upload and a model selection (`custom_cnn` or `mobilenetv2`). "
        "Runs prediction and computes a genuine Grad-CAM heatmap from gradients of the "
        "Crack sigmoid output with respect to the selected convolutional feature maps. "
        "Returns the prediction, target layer, and PNG heatmap/overlay images as base64 strings."
    ),
    responses={
        400: {"description": "Invalid input (file, model, or alpha)"},
        404: {"description": "Analysis history record not found (when analysis_id is provided)"},
        413: {"description": "Uploaded file is too large"},
        422: {"description": "Grad-CAM could not be computed reliably"},
        503: {"description": "Requested model is unavailable"},
        500: {"description": "Unexpected server error"},
    },
)
async def gradcam(
    request: Request,
    file: UploadFile = File(..., description="Concrete surface image (JPG/JPEG/PNG)"),
    model: GradCAMModelSelection = Form(..., description="Model to explain: 'custom_cnn' or 'mobilenetv2'"),
    alpha: float = Form(0.4, description="Overlay blend factor between 0 and 1 (default 0.4)"),
    analysis_id: Optional[str] = Form(None, description="Optional analysis history ID to attach this Grad-CAM to"),
) -> GradCAMResponse:
    settings = get_settings()
    registry = getattr(request.app.state, "model_registry", None)
    if registry is None:
        raise HTTPException(status_code=503, detail="Model registry is not initialized.")

    allowed = {"custom_cnn", "mobilenetv2"}
    if model not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid model selection '{model}'. Allowed values: custom_cnn, mobilenetv2.",
        )

    try:
        alpha_value = float(alpha)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="alpha must be a number between 0 and 1.") from exc
    if not (0.0 <= alpha_value <= 1.0):
        raise HTTPException(status_code=400, detail="alpha must be between 0 and 1.")

    # If attaching to history, ensure the target record exists before expensive compute.
    if analysis_id:
        existing = await asyncio.to_thread(get_analysis, settings, analysis_id)
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")

    filename = file.filename or ""
    content_type = file.content_type

    max_bytes = settings.max_upload_bytes
    try:
        file_bytes = await file.read(max_bytes + 1)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to read uploaded file for Grad-CAM")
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
        image_batch, _orig_dims, original_rgb = read_and_preprocess_image_with_original(
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
            target_size=(settings.input_width, settings.input_height),
            max_bytes=max_bytes,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error while preprocessing image '%s' for Grad-CAM", filename)
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.") from exc

    try:
        entry = registry.get(model)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=f"Unknown model '{model}'.") from exc

    if not entry.available or entry.model is None:
        reason = entry.load_error or "model is not loaded"
        raise HTTPException(status_code=503, detail=f"Model '{model}' is unavailable: {reason}")

    try:
        result = await asyncio.to_thread(
            compute_gradcam,
            entry=entry,
            image_batch=image_batch,
            original_rgb=original_rgb,
            alpha=alpha_value,
            classification_threshold=float(settings.classification_threshold),
        )
    except GradCAMError as exc:
        logger.warning("Grad-CAM failed for model '%s' (%s): %s", model, filename, exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected Grad-CAM failure for model '%s' (%s)", model, filename)
        raise HTTPException(status_code=500, detail="Grad-CAM failed due to an internal error.") from exc

    attached_analysis_id: str | None = None
    if analysis_id:
        try:
            ensure_storage_dirs(settings)
            heatmap_bytes = base64.b64decode(result.heatmap_png_base64.encode("ascii"), validate=True)
            overlay_bytes = base64.b64decode(result.overlay_png_base64.encode("ascii"), validate=True)
            heatmap_name = safe_filename(f"{result.model_id}_heatmap.png", default_ext=".png")
            overlay_name = safe_filename(f"{result.model_id}_overlay.png", default_ext=".png")
            heatmap_path = save_bytes(directory=settings.gradcam_dir, filename=heatmap_name, data=heatmap_bytes)
            overlay_path = save_bytes(directory=settings.gradcam_dir, filename=overlay_name, data=overlay_bytes)
            updated = await asyncio.to_thread(
                attach_gradcam,
                settings,
                analysis_id=analysis_id,
                model_id=result.model_id,
                model_name=result.model_name,
                target_layer=result.target_layer,
                predicted_class=result.predicted_class,
                p_crack=result.p_crack,
                p_no_crack=result.p_no_crack,
                processing_time_ms=result.gradcam_time_ms,
                heatmap_path=relative_to_storage(heatmap_path, settings),
                overlay_path=relative_to_storage(overlay_path, settings),
            )
            if updated is None:
                raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
            attached_analysis_id = analysis_id
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed to attach Grad-CAM to analysis '%s'", analysis_id)
            # The explanation itself succeeded; do not fail the response.
            attached_analysis_id = None

    return GradCAMResponse(
        filename=filename,
        model_id=result.model_id,  # type: ignore[arg-type]
        model_name=result.model_name,
        predicted_class=result.predicted_class,  # type: ignore[arg-type]
        p_crack=result.p_crack,
        p_no_crack=result.p_no_crack,
        target_layer=result.target_layer,
        heatmap_png_base64=result.heatmap_png_base64,
        overlay_png_base64=result.overlay_png_base64,
        processing_time_ms=result.gradcam_time_ms,
        analysis_id=attached_analysis_id,
    )
