from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.schemas.prediction import ModelInfo, ModelsResponse

router = APIRouter(tags=["Models"])


@router.get(
    "/models",
    response_model=ModelsResponse,
    summary="List available models",
    description=(
        "Returns configured model IDs, names, availability, input dimensions, "
        "output information, and the classification threshold."
    ),
)
def list_models(request: Request) -> ModelsResponse:
    settings = get_settings()
    registry = getattr(request.app.state, "model_registry", None)

    items: list[ModelInfo] = []
    for model_id, path in settings.model_paths.items():
        name = "Custom CNN" if model_id == "custom_cnn" else "MobileNetV2"
        if registry is not None:
            entry = registry.get(model_id)
            available = entry.available
            error = entry.load_error
            input_shape = entry.input_shape
            output_shape = entry.output_shape
        else:
            available = False
            error = "Model registry not initialized"
            input_shape = None
            output_shape = None

        # Prefer actual loaded shapes; fall back to expected contract.
        h = settings.input_height
        w = settings.input_width
        input_dims = {
            "height": h,
            "width": w,
            "channels": 3,
        }
        if input_shape and len(input_shape) == 4:
            # (None, H, W, C)
            _, sh, sw, sc = input_shape
            if isinstance(sh, int):
                input_dims["height"] = sh
            if isinstance(sw, int):
                input_dims["width"] = sw
            if isinstance(sc, int):
                input_dims["channels"] = sc

        output_info: dict[str, object] = {
            "name": "P(Crack)",
            "shape": list(output_shape) if output_shape else [None, 1],
            "activation": "sigmoid",
            "classes": ["No Crack", "Crack"],
            "positive_class": "Crack",
        }

        items.append(
            ModelInfo(
                id=model_id,  # type: ignore[arg-type]
                name=name,
                available=available,
                input_dimensions=input_dims,
                output=output_info,
                classification_threshold=settings.classification_threshold,
                error=error,
            )
        )

    return ModelsResponse(threshold=settings.classification_threshold, models=items)
