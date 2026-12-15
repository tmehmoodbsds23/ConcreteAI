from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np

from app.core.config import Settings

logger = logging.getLogger(__name__)


MODEL_DISPLAY_NAMES: dict[str, str] = {
    "custom_cnn": "Custom CNN",
    "mobilenetv2": "MobileNetV2",
}


@dataclass
class LoadedModel:
    model_id: str
    name: str
    path: Path
    model: Any = None
    available: bool = False
    load_error: Optional[str] = None
    input_shape: Optional[tuple] = None
    output_shape: Optional[tuple] = None
    warmup_ok: bool = False


class ModelRegistry:
    """Loads and holds the application's trained Keras models."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._models: dict[str, LoadedModel] = {}

    @property
    def models(self) -> dict[str, LoadedModel]:
        return self._models

    def get(self, model_id: str) -> LoadedModel:
        if model_id not in self._models:
            raise KeyError(f"Unknown model id: {model_id}")
        return self._models[model_id]

    def is_ready(self) -> bool:
        return bool(self._models) and all(m.available for m in self._models.values())

    def load_all(self) -> None:
        """Load all configured models once. Intended to be called at startup."""
        try:
            import keras  # type: ignore
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                "Standalone Keras 3 is required but could not be imported. "
                "Ensure `keras==3.15.1` is installed in the active environment."
            ) from exc

        keras_version = getattr(keras, "__version__", "unknown")
        logger.info("Using standalone Keras for model loading (version=%s)", keras_version)
        if keras_version != "3.15.1":
            logger.warning(
                "Expected Keras 3.15.1 but found %s. Proceeding, but verify compatibility.",
                keras_version,
            )

        for model_id, path in self.settings.model_paths.items():
            entry = LoadedModel(
                model_id=model_id,
                name=MODEL_DISPLAY_NAMES.get(model_id, model_id),
                path=Path(path),
            )
            self._models[model_id] = entry
            self._load_single(entry, keras)

        # Summary
        loaded = [m.model_id for m in self._models.values() if m.available]
        failed = [m.model_id for m in self._models.values() if not m.available]
        if failed:
            logger.error("Model loading completed with failures. loaded=%s failed=%s", loaded, failed)
        else:
            logger.info("All models loaded successfully: %s", loaded)

    def _load_single(self, entry: LoadedModel, keras_module: Any) -> None:
        path = entry.path
        logger.info("Loading model '%s' from %s", entry.model_id, path)
        if not path.exists():
            entry.load_error = f"Model file not found: {path}"
            logger.error("%s", entry.load_error)
            return

        try:
            model = keras_module.models.load_model(path, compile=False)
        except Exception as exc:  # noqa: BLE001
            entry.load_error = f"Failed to load model '{entry.model_id}' from {path}: {exc}"
            logger.exception("Failed to load model '%s'", entry.model_id)
            return

        try:
            input_shape = tuple(model.input_shape) if model.input_shape is not None else None
            output_shape = tuple(model.output_shape) if model.output_shape is not None else None
        except Exception as exc:  # noqa: BLE001
            entry.load_error = f"Loaded model '{entry.model_id}' but could not read shapes: {exc}"
            logger.exception("Failed to inspect model '%s'", entry.model_id)
            return

        # Basic contract validation
        expected_h = self.settings.input_height
        expected_w = self.settings.input_width
        shape_errors: list[str] = []
        if input_shape != (None, expected_h, expected_w, 3):
            shape_errors.append(
                f"unexpected input_shape {input_shape} (expected (None, {expected_h}, {expected_w}, 3))"
            )
        if output_shape != (None, 1):
            shape_errors.append(f"unexpected output_shape {output_shape} (expected (None, 1))")
        if shape_errors:
            entry.load_error = f"Model '{entry.model_id}' shape validation failed: {'; '.join(shape_errors)}"
            logger.error("%s", entry.load_error)
            return

        entry.model = model
        entry.input_shape = input_shape
        entry.output_shape = output_shape

        # Warm-up inference
        try:
            self._warmup(entry)
            entry.warmup_ok = True
        except Exception as exc:  # noqa: BLE001
            entry.load_error = f"Model '{entry.model_id}' loaded but warm-up inference failed: {exc}"
            entry.model = None
            entry.available = False
            logger.exception("Warm-up failed for model '%s'", entry.model_id)
            return

        entry.available = True
        logger.info(
            "Model '%s' ready (input_shape=%s, output_shape=%s, warmup=ok)",
            entry.model_id,
            entry.input_shape,
            entry.output_shape,
        )

    def _warmup(self, entry: LoadedModel) -> None:
        """Run a small dummy inference to ensure the model is executable."""
        assert entry.model is not None
        h = self.settings.input_height
        w = self.settings.input_width
        dummy = np.zeros((1, h, w, 3), dtype=np.float32)
        pred = entry.model.predict(dummy, verbose=0)
        arr = np.asarray(pred)
        if arr.shape != (1, 1):
            raise RuntimeError(f"warm-up output shape {arr.shape} != (1, 1)")
        value = float(arr.squeeze())
        if not np.isfinite(value):
            raise RuntimeError(f"warm-up produced non-finite output: {value}")
        # Sigmoid should be in [0,1], but be defensive
        if value < 0.0 or value > 1.0:
            raise RuntimeError(f"warm-up output outside [0,1]: {value}")

    def status_summary(self) -> dict[str, str]:
        summary: dict[str, str] = {}
        for model_id, entry in self._models.items():
            if entry.available:
                summary[model_id] = "loaded"
            elif entry.load_error:
                summary[model_id] = "error"
            else:
                summary[model_id] = "unavailable"
        # Ensure known models appear even if load_all wasn't called
        for model_id in self.settings.model_paths:
            summary.setdefault(model_id, "unavailable")
        return summary
