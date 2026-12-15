from __future__ import annotations

import csv
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.schemas.prediction import MetricRow, MetricsResponse

router = APIRouter(tags=["Metrics"])


def _safe_float(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip()
    if text == "" or text.lower() in {"na", "n/a", "none", "null"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _read_metrics_csv(path: Path) -> list[MetricRow]:
    if not path.exists():
        raise FileNotFoundError(f"Metrics file not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        raise ValueError("Metrics file is empty or missing data rows.")

    metrics: list[MetricRow] = []
    for row in rows:
        model_name = (row.get("Model") or row.get("model") or "").strip()
        if not model_name:
            # Skip blank rows
            continue
        metrics.append(
            MetricRow(
                model=model_name,
                accuracy=_safe_float(row.get("Accuracy") or row.get("accuracy")),
                precision=_safe_float(row.get("Precision") or row.get("precision")),
                recall=_safe_float(row.get("Recall") or row.get("recall")),
                f1_score=_safe_float(row.get("F1-score") or row.get("f1_score") or row.get("F1")),
                roc_auc=_safe_float(row.get("ROC-AUC") or row.get("roc_auc") or row.get("AUC")),
            )
        )

    if not metrics:
        raise ValueError("Metrics file did not contain any valid metric rows.")
    return metrics


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    summary="Get model evaluation metrics",
    description=(
        "Returns evaluation metrics for the available models, read from the project's "
        "model_comparison.csv. Values are reported as stored in the CSV."
    ),
)
def get_metrics() -> MetricsResponse:
    settings = get_settings()
    path = settings.metrics_csv_path
    try:
        metrics = _read_metrics_csv(path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail="Failed to read metrics.") from exc

    # Return path relative name for clarity without leaking full local path.
    return MetricsResponse(source=path.name, metrics=metrics)
