from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response

from app.core.config import get_settings
from app.schemas.history import (
    HistoryDeleteResponse,
    HistoryGradCAM,
    HistoryItem,
    HistoryListResponse,
    HistoryResult,
)
from app.services.history_service import delete_analysis, get_analysis, list_analyses
from app.services.report_service import build_analysis_report_pdf
from app.services.storage_service import resolve_storage_path

logger = logging.getLogger(__name__)

router = APIRouter(tags=["History"])


def _to_item(record: dict) -> HistoryItem:
    aid = record["id"]
    gradcams = [
        HistoryGradCAM(
            model_id=g["model_id"],
            model_name=g["model_name"],
            target_layer=g["target_layer"],
            predicted_class=g["predicted_class"],
            p_crack=float(g["p_crack"]),
            p_no_crack=float(g["p_no_crack"]),
            processing_time_ms=float(g["processing_time_ms"]),
            created_at=g["created_at"],
            heatmap_url=f"/api/history/{aid}/gradcam/{g['model_id']}/heatmap",
            overlay_url=f"/api/history/{aid}/gradcam/{g['model_id']}/overlay",
        )
        for g in (record.get("gradcam") or [])
    ]
    results = [HistoryResult(**r) for r in (record.get("results") or [])]
    return HistoryItem(
        id=aid,
        created_at=record["created_at"],
        filename=record["filename"],
        image_url=f"/api/history/{aid}/image",
        image_width=record.get("image_width"),
        image_height=record.get("image_height"),
        selected_model=record["selected_model"],
        summary_predicted_class=record.get("summary_predicted_class"),
        summary_p_crack=record.get("summary_p_crack"),
        summary_p_no_crack=record.get("summary_p_no_crack"),
        summary_confidence=record.get("summary_confidence"),
        summary_inference_time_ms=record.get("summary_inference_time_ms"),
        status=record.get("status", "completed"),
        results=results,
        gradcam=gradcams,
        has_gradcam=len(gradcams) > 0,
    )


@router.get(
    "/history",
    response_model=HistoryListResponse,
    summary="List analysis history",
    description="Returns saved local analysis records, newest first, with pagination and optional filters.",
)
async def get_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    model: Optional[str] = Query(None, description="Filter by selected model: custom_cnn, mobilenetv2, or both"),
    predicted_class: Optional[str] = Query(None, description="Filter by summary predicted class: Crack, No Crack, or Mixed"),
) -> HistoryListResponse:
    settings = get_settings()
    if model is not None and model not in {"custom_cnn", "mobilenetv2", "both"}:
        raise HTTPException(status_code=400, detail="Invalid model filter.")
    if predicted_class is not None and predicted_class not in {"Crack", "No Crack", "Mixed"}:
        raise HTTPException(status_code=400, detail="Invalid predicted_class filter.")

    data = await asyncio.to_thread(
        list_analyses,
        settings,
        page=page,
        page_size=page_size,
        model=model,
        predicted_class=predicted_class,
    )
    return HistoryListResponse(
        items=[_to_item(r) for r in data["items"]],
        page=data["page"],
        page_size=data["page_size"],
        total=data["total"],
        total_pages=data["total_pages"],
    )


@router.get(
    "/history/{analysis_id}",
    response_model=HistoryItem,
    summary="Get analysis history detail",
)
async def get_history_item(analysis_id: str) -> HistoryItem:
    settings = get_settings()
    record = await asyncio.to_thread(get_analysis, settings, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
    return _to_item(record)


@router.delete(
    "/history/{analysis_id}",
    response_model=HistoryDeleteResponse,
    summary="Delete an analysis history record",
)
async def delete_history_item(analysis_id: str) -> HistoryDeleteResponse:
    settings = get_settings()
    deleted = await asyncio.to_thread(delete_analysis, settings, analysis_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
    return HistoryDeleteResponse(deleted=True, id=analysis_id)


@router.get(
    "/history/{analysis_id}/image",
    summary="Get the stored original image for an analysis",
)
async def get_history_image(analysis_id: str) -> FileResponse:
    settings = get_settings()
    record = await asyncio.to_thread(get_analysis, settings, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
    rel = record.get("stored_image_path")
    try:
        path = resolve_storage_path(rel, settings)
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Stored image path is invalid.") from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored image file is missing.")
    media_type = "image/png"
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        media_type = "image/jpeg"
    return FileResponse(path, media_type=media_type, filename=path.name)


@router.get(
    "/history/{analysis_id}/gradcam/{model_id}/{kind}",
    summary="Get a stored Grad-CAM image for an analysis",
)
async def get_history_gradcam_image(analysis_id: str, model_id: str, kind: str) -> FileResponse:
    settings = get_settings()
    if model_id not in {"custom_cnn", "mobilenetv2"}:
        raise HTTPException(status_code=400, detail="Invalid model id.")
    if kind not in {"heatmap", "overlay"}:
        raise HTTPException(status_code=400, detail="Invalid image kind.")
    record = await asyncio.to_thread(get_analysis, settings, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
    match = None
    for g in record.get("gradcam") or []:
        if g.get("model_id") == model_id:
            match = g
            break
    if match is None:
        raise HTTPException(status_code=404, detail="Grad-CAM not found for this analysis/model.")
    rel = match.get("heatmap_path") if kind == "heatmap" else match.get("overlay_path")
    try:
        path = resolve_storage_path(rel, settings)
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Stored Grad-CAM path is invalid.") from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored Grad-CAM image file is missing.")
    return FileResponse(path, media_type="image/png", filename=path.name)


@router.get(
    "/history/{analysis_id}/report",
    summary="Download a PDF report for an analysis",
)
async def get_history_report(analysis_id: str, request: Request) -> Response:
    settings = get_settings()
    record = await asyncio.to_thread(get_analysis, settings, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Analysis record '{analysis_id}' was not found.")
    try:
        pdf_bytes = await asyncio.to_thread(build_analysis_report_pdf, settings=settings, record=record)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to generate PDF report for analysis '%s'", analysis_id)
        raise HTTPException(status_code=500, detail="Failed to generate PDF report.") from exc

    headers = {
        "Content-Disposition": f'attachment; filename="concreteai-report-{analysis_id}.pdf"'
    }
    return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)
