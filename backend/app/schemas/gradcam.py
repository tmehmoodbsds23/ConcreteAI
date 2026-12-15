from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


GradCAMModelId = Literal["custom_cnn", "mobilenetv2"]


class GradCAMResponse(BaseModel):
    filename: str
    model_id: GradCAMModelId
    model_name: str
    predicted_class: Literal["Crack", "No Crack"]
    p_crack: float = Field(..., ge=0.0, le=1.0, description="Sigmoid probability P(Crack)")
    p_no_crack: float = Field(..., ge=0.0, le=1.0, description="1 - P(Crack)")
    target_layer: str = Field(..., description="Convolutional layer used for Grad-CAM")
    heatmap_png_base64: str = Field(..., description="PNG heatmap encoded as base64")
    overlay_png_base64: str = Field(..., description="PNG overlay encoded as base64")
    processing_time_ms: float = Field(..., ge=0.0, description="Grad-CAM processing time in milliseconds")
    analysis_id: Optional[str] = Field(
        default=None,
        description="Local history record ID when Grad-CAM is attached to an analysis.",
    )
