from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np

from app.core.config import Settings
from app.services.model_registry import ModelRegistry

logger = logging.getLogger(__name__)


class ModelUnavailableError(RuntimeError):
    """Raised when a requested model is not available."""


class InferenceService:
    """Runs crack-detection inference using loaded models."""

    def __init__(self, registry: ModelRegistry, settings: Settings) -> None:
        self.registry = registry
        self.settings = settings

    def predict(self, *, model_id: str, image_batch: np.ndarray) -> dict[str, Any]:
        """Run inference for a single model and return a normalized result dict.

        The input `image_batch` must already be preprocessed:
        shape (1, 224, 224, 3), float32, RGB, pixel values in [0, 255].
        """
        entry = self.registry.get(model_id)
        if not entry.available or entry.model is None:
            reason = entry.load_error or "model is not loaded"
            raise ModelUnavailableError(f"Model '{model_id}' is unavailable: {reason}")

        threshold = float(self.settings.classification_threshold)

        start = time.perf_counter()
        raw = entry.model.predict(image_batch, verbose=0)
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        arr = np.asarray(raw)
        if arr.shape != (1, 1):
            raise RuntimeError(
                f"Model '{model_id}' returned unexpected prediction shape {arr.shape}; expected (1, 1)."
            )

        p_crack = float(arr.squeeze())
        if not np.isfinite(p_crack):
            raise RuntimeError(f"Model '{model_id}' returned a non-finite prediction: {p_crack}")
        # Clamp defensively to [0,1] for floating point drift; sigmoid should already be in range.
        p_crack = min(1.0, max(0.0, p_crack))
        p_no_crack = 1.0 - p_crack

        if p_crack >= threshold:
            predicted_class = "Crack"
            confidence = p_crack
        else:
            predicted_class = "No Crack"
            confidence = p_no_crack

        return {
            "model_id": entry.model_id,
            "model_name": entry.name,
            "predicted_class": predicted_class,
            "p_crack": p_crack,
            "p_no_crack": p_no_crack,
            "confidence": confidence,
            "inference_time_ms": elapsed_ms,
        }

    def predict_selected(self, *, selection: str, image_batch: np.ndarray) -> list[dict[str, Any]]:
        """Run inference for the selected model option ('custom_cnn', 'mobilenetv2', or 'both')."""
        if selection == "both":
            model_ids = ["custom_cnn", "mobilenetv2"]
        elif selection in ("custom_cnn", "mobilenetv2"):
            model_ids = [selection]
        else:
            raise ValueError("model must be one of: 'custom_cnn', 'mobilenetv2', 'both'")

        results: list[dict[str, Any]] = []
        for model_id in model_ids:
            results.append(self.predict(model_id=model_id, image_batch=image_batch))
        return results
