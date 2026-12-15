from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


ModelId = Literal["custom_cnn", "mobilenetv2"]
ModelSelection = Literal["custom_cnn", "mobilenetv2", "both"]


class HistoryResult(BaseModel):
    model_id: ModelId
    model_name: str
    predicted_class: Literal["Crack", "No Crack"]
    p_crack: float = Field(..., ge=0.0, le=1.0)
    p_no_crack: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    inference_time_ms: float = Field(..., ge=0.0)


class HistoryGradCAM(BaseModel):
    model_id: ModelId
    model_name: str
    target_layer: str
    predicted_class: Literal["Crack", "No Crack"]
    p_crack: float = Field(..., ge=0.0, le=1.0)
    p_no_crack: float = Field(..., ge=0.0, le=1.0)
    processing_time_ms: float = Field(..., ge=0.0)
    created_at: str
    heatmap_url: str
    overlay_url: str


class HistoryItem(BaseModel):
    id: str
    created_at: str
    filename: str
    image_url: str
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    selected_model: ModelSelection
    summary_predicted_class: Optional[str] = None
    summary_p_crack: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    summary_p_no_crack: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    summary_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    summary_inference_time_ms: Optional[float] = Field(default=None, ge=0.0)
    status: str
    results: list[HistoryResult] = Field(default_factory=list)
    gradcam: list[HistoryGradCAM] = Field(default_factory=list)
    has_gradcam: bool = False


class HistoryListResponse(BaseModel):
    items: list[HistoryItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class HistoryDeleteResponse(BaseModel):
    deleted: bool
    id: str
