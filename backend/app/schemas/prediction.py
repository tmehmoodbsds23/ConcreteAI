from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


ModelId = Literal["custom_cnn", "mobilenetv2"]
ModelSelection = Literal["custom_cnn", "mobilenetv2", "both"]


class HealthResponse(BaseModel):
    status: str = Field(..., description="Overall application status")
    app_name: str
    version: str
    models_loaded: bool
    model_status: dict[str, str] = Field(
        ..., description="Per-model load status (loaded/error/unavailable)"
    )


class ModelInfo(BaseModel):
    id: ModelId
    name: str
    available: bool
    input_dimensions: dict[str, int] = Field(
        ..., description="Expected model input dimensions (height, width, channels)"
    )
    output: dict[str, object] = Field(
        ..., description="Model output description"
    )
    classification_threshold: float
    error: Optional[str] = Field(
        default=None, description="Load error message when the model is unavailable"
    )


class ModelsResponse(BaseModel):
    threshold: float
    models: list[ModelInfo]


class MetricRow(BaseModel):
    model: str
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = Field(default=None, alias="f1_score")
    roc_auc: Optional[float] = None

    model_config = {"populate_by_name": True}


class MetricsResponse(BaseModel):
    source: str
    metrics: list[MetricRow]


class ImageDimensions(BaseModel):
    width: int
    height: int


class PredictionResult(BaseModel):
    model_id: ModelId
    model_name: str
    predicted_class: Literal["Crack", "No Crack"]
    p_crack: float = Field(..., ge=0.0, le=1.0, description="Sigmoid probability P(Crack)")
    p_no_crack: float = Field(..., ge=0.0, le=1.0, description="1 - P(Crack)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in predicted class")
    inference_time_ms: float = Field(..., ge=0.0)


class PredictionResponse(BaseModel):
    filename: str
    image_dimensions: ImageDimensions
    selected_model: ModelSelection
    results: list[PredictionResult]
    analysis_id: Optional[str] = Field(
        default=None,
        description="Local history record ID for this successful analysis (Phase 5).",
    )


class ErrorResponse(BaseModel):
    detail: str
