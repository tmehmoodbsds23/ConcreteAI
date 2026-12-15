from __future__ import annotations

import base64
import io
import logging
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np
from PIL import Image

from app.services.model_registry import LoadedModel

logger = logging.getLogger(__name__)


class GradCAMError(RuntimeError):
    """Raised when Grad-CAM cannot be computed reliably for a model/input."""


@dataclass
class GradCAMResult:
    model_id: str
    model_name: str
    target_layer: str
    heatmap_png_base64: str
    overlay_png_base64: str
    predicted_class: str
    p_crack: float
    p_no_crack: float
    gradcam_time_ms: float


# Target layer configuration. The primary layer is tried first; fallbacks are
# used only for the same model if the primary cannot produce a valid gradient.
TARGET_LAYERS: dict[str, list[str]] = {
    "custom_cnn": ["conv2d_7", "activation_3", "conv2d_5"],
    "mobilenetv2": ["out_relu"],
}


def _get_tf():
    try:
        import tensorflow as tf  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            "TensorFlow is required for Grad-CAM but could not be imported."
        ) from exc
    return tf


def _get_keras():
    try:
        import keras  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            "Keras is required for Grad-CAM but could not be imported."
        ) from exc
    return keras


def _encode_png_base64(rgb_array: np.ndarray) -> str:
    """Encode an RGB uint8 array as a PNG base64 string."""
    if rgb_array.ndim != 3 or rgb_array.shape[2] != 3:
        raise GradCAMError(f"Expected RGB image with shape (H,W,3), got {rgb_array.shape}.")
    if rgb_array.dtype != np.uint8:
        rgb_array = np.clip(rgb_array, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgb_array, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _jet_colormap(values: np.ndarray) -> np.ndarray:
    """Map values in [0,1] to an RGB uint8 jet-like colormap (deterministic)."""
    v = np.clip(values.astype(np.float32), 0.0, 1.0)
    # Jet-like ramp: blue->cyan->green->yellow->red
    r = np.clip(1.5 - np.abs(4.0 * v - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * v - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * v - 1.0), 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1)
    return (rgb * 255.0).astype(np.uint8)


def _normalize_heatmap(cam: np.ndarray) -> np.ndarray:
    """Normalize a CAM to [0,1] safely. Returns zeros if constant/invalid."""
    cam = np.asarray(cam, dtype=np.float32)
    if not np.isfinite(cam).all():
        # Replace non-finite values before normalization.
        cam = np.where(np.isfinite(cam), cam, 0.0).astype(np.float32)
    cam = np.maximum(cam, 0.0)  # ReLU
    max_val = float(cam.max())
    min_val = float(cam.min())
    if not np.isfinite(max_val) or not np.isfinite(min_val) or max_val <= 0.0:
        return np.zeros_like(cam, dtype=np.float32)
    denom = max_val - min_val
    if denom <= 1e-12:
        # Constant map after ReLU; if positive constant, return ones, else zeros.
        return np.zeros_like(cam, dtype=np.float32) if max_val <= 0.0 else np.ones_like(cam, dtype=np.float32)
    normalized = (cam - min_val) / denom
    normalized = np.clip(normalized, 0.0, 1.0)
    if not np.isfinite(normalized).all():
        return np.zeros_like(cam, dtype=np.float32)
    return normalized.astype(np.float32)


def _resize_heatmap(heatmap_2d: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize a 2D heatmap in [0,1] to (height, width) using bilinear resampling."""
    if heatmap_2d.ndim != 2:
        raise GradCAMError(f"Heatmap must be 2D, got shape {heatmap_2d.shape}.")
    if width < 1 or height < 1:
        raise GradCAMError("Target dimensions must be positive.")
    # PIL expects (width, height). Use bilinear for smooth heatmap resizing.
    img = Image.fromarray(np.clip(heatmap_2d, 0.0, 1.0).astype(np.float32), mode="F")
    resized = img.resize((width, height), resample=Image.Resampling.BILINEAR)
    arr = np.asarray(resized, dtype=np.float32)
    # Resize can introduce tiny float drift.
    return np.clip(arr, 0.0, 1.0)


def _make_overlay(original_rgb: np.ndarray, heatmap_resized: np.ndarray, alpha: float) -> np.ndarray:
    """Blend a jet-colored heatmap over the original RGB image."""
    if original_rgb.ndim != 3 or original_rgb.shape[2] != 3:
        raise GradCAMError(f"Original image must be RGB (H,W,3), got {original_rgb.shape}.")
    if heatmap_resized.shape != original_rgb.shape[:2]:
        raise GradCAMError(
            f"Heatmap size {heatmap_resized.shape} does not match image size {original_rgb.shape[:2]}."
        )
    alpha = float(alpha)
    if not np.isfinite(alpha) or alpha < 0.0 or alpha > 1.0:
        raise GradCAMError("alpha must be between 0 and 1.")

    base = np.clip(original_rgb.astype(np.float32), 0.0, 255.0)
    heat_rgb = _jet_colormap(heatmap_resized).astype(np.float32)
    overlay = (1.0 - alpha) * base + alpha * heat_rgb
    return np.clip(overlay, 0.0, 255.0).astype(np.uint8)

_GRAD_MODEL_CACHE: dict[tuple[int, str], Any] = {}


def _find_layer_location(model: Any, layer_name: str) -> tuple[str, Any, Optional[Any]]:
    """Locate a layer by name.

    Returns:
        ("top", layer, None) if found in the top-level model.
        ("nested", layer, parent_model) if found inside a nested model.
    Raises GradCAMError if not found.
    """
    # Top-level first
    try:
        layer = model.get_layer(layer_name)
        return ("top", layer, None)
    except Exception:
        pass

    # Search nested models (one level deep, which matches our architectures)
    for top_layer in getattr(model, "layers", []):
        if hasattr(top_layer, "get_layer") and hasattr(top_layer, "layers"):
            try:
                nested = top_layer.get_layer(layer_name)
                return ("nested", nested, top_layer)
            except Exception:
                continue

    raise GradCAMError(
        f"Target layer '{layer_name}' was not found in the model or its nested submodels."
    )


def _validate_spatial_layer(layer: Any, layer_name: str) -> None:
    """Ensure the layer output is spatial (rank 4: batch, H, W, C)."""
    try:
        shape = layer.output.shape
        rank = len(shape)
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            f"Could not inspect output shape for target layer '{layer_name}': {exc}"
        ) from exc
    if rank != 4:
        raise GradCAMError(
            f"Target layer '{layer_name}' output is not spatial (expected rank-4 HxWxC, got shape {shape})."
        )
    h = shape[1]
    w = shape[2]
    c = shape[3]
    if h is not None and int(h) < 1:
        raise GradCAMError(f"Target layer '{layer_name}' has invalid height {h}.")
    if w is not None and int(w) < 1:
        raise GradCAMError(f"Target layer '{layer_name}' has invalid width {w}.")
    if c is not None and int(c) < 1:
        raise GradCAMError(f"Target layer '{layer_name}' has invalid channel count {c}.")


def _build_grad_model_direct(model: Any, target_layer_name: str) -> tuple[Any, str]:
    """Build a gradient model for a target layer in the top-level model."""
    keras = _get_keras()
    location, layer, _parent = _find_layer_location(model, target_layer_name)
    if location != "top":
        raise GradCAMError(
            f"Layer '{target_layer_name}' is nested; direct grad model is not applicable."
        )
    _validate_spatial_layer(layer, target_layer_name)
    try:
        grad_model = keras.Model(
            inputs=model.inputs,
            outputs=[layer.output, model.output],
        )
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            f"Failed to build Grad-CAM model for top-level layer '{target_layer_name}': {exc}"
        ) from exc
    return grad_model, target_layer_name


def _build_grad_model_nested(model: Any, target_layer_name: str) -> tuple[Any, str]:
    """Build a gradient model for a target layer inside a nested Functional submodel.

    This rebuilds the outer graph by reusing existing layer instances (no weight
    changes). It avoids cross-graph symbol issues in Keras 3 when a nested layer
    output is not directly connected to the outer model's symbolic inputs.
    """
    keras = _get_keras()
    location, target_layer, parent = _find_layer_location(model, target_layer_name)
    if location != "nested" or parent is None:
        raise GradCAMError(
            f"Layer '{target_layer_name}' is not nested inside a submodel."
        )
    _validate_spatial_layer(target_layer, target_layer_name)

    # Build a submodel exposing the target conv output from the nested backbone.
    try:
        nested_submodel = keras.Model(
            inputs=parent.inputs,
            outputs=target_layer.output,
        )
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            f"Failed to build nested submodel for layer '{target_layer_name}': {exc}"
        ) from exc

    # Rebuild the outer graph by reusing the existing layer instances.
    # This preserves weights because we call the same layer objects.
    try:
        x_in = model.inputs
        if isinstance(x_in, list):
            if len(x_in) != 1:
                raise GradCAMError("Grad-CAM supports single-input models only.")
            x_in = x_in[0]

        # Find the index of the nested parent layer in the outer model.
        parent_index = None
        for idx, layer in enumerate(model.layers):
            if layer is parent:
                parent_index = idx
                break
        if parent_index is None:
            raise GradCAMError(
                f"Nested parent layer '{getattr(parent, 'name', '?')}' was not found in outer model layers."
            )

        # Apply layers before the nested backbone (e.g., Rescaling).
        x = x_in
        for layer in model.layers[:parent_index]:
            # Skip InputLayer - it does not transform tensors.
            if layer.__class__.__name__ == "InputLayer":
                continue
            x = layer(x)

        # Apply nested submodel to get spatial conv features.
        conv_out = nested_submodel(x)

        # Apply remaining top layers after the nested backbone.
        y = conv_out
        for layer in model.layers[parent_index + 1:]:
            y = layer(y)

        grad_model = keras.Model(inputs=model.inputs, outputs=[conv_out, y])
    except GradCAMError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise GradCAMError(
            f"Failed to rebuild outer graph for nested target layer '{target_layer_name}': {exc}"
        ) from exc

    # Sanity check: ensure the rebuilt model produces the expected output shape.
    try:
        out_shape = grad_model.output_shape
    except Exception:
        out_shape = None
    if out_shape is not None:
        # output_shape is [conv_shape, pred_shape]
        try:
            pred_shape = tuple(out_shape[1])
            if pred_shape != (None, 1):
                raise GradCAMError(
                    f"Rebuilt Grad-CAM model has unexpected prediction shape {pred_shape} (expected (None, 1))."
                )
        except GradCAMError:
            raise
        except Exception:
            # If shape introspection is odd, defer to runtime check.
            pass

    return grad_model, target_layer_name


def _build_grad_model(model: Any, model_id: str, target_layer_name: str) -> tuple[Any, str]:
    """Build or retrieve a cached gradient model for the requested target layer."""
    cache_key = (id(model), target_layer_name)
    cached = _GRAD_MODEL_CACHE.get(cache_key)
    if cached is not None:
        return cached, target_layer_name

    location, _layer, _parent = _find_layer_location(model, target_layer_name)
    if location == "top":
        grad_model, resolved = _build_grad_model_direct(model, target_layer_name)
    else:
        grad_model, resolved = _build_grad_model_nested(model, target_layer_name)

    _GRAD_MODEL_CACHE[cache_key] = grad_model
    logger.info("Built Grad-CAM model for '%s' using target layer '%s' (%s)", model_id, resolved, location)
    return grad_model, resolved

def _resolve_target_layers(model_id: str) -> list[str]:
    candidates = TARGET_LAYERS.get(model_id)
    if not candidates:
        raise GradCAMError(f"No Grad-CAM target layer configured for model '{model_id}'.")
    return list(candidates)


def compute_gradcam(
    *,
    entry: LoadedModel,
    image_batch: np.ndarray,
    original_rgb: np.ndarray,
    alpha: float = 0.4,
    classification_threshold: float = 0.5,
) -> GradCAMResult:
    """Compute Grad-CAM for a loaded model and a preprocessed image batch.

    Args:
        entry: Loaded model registry entry.
        image_batch: Preprocessed float32 batch (1, 224, 224, 3) in [0,255].
        original_rgb: Original image as RGB uint8/float array (H, W, 3) at original size.
        alpha: Overlay blend factor in [0,1].
        classification_threshold: Threshold used for class label.

    Returns:
        GradCAMResult with base64 PNG heatmap and overlay.
    """
    tf = _get_tf()

    if not entry.available or entry.model is None:
        reason = entry.load_error or "model is not loaded"
        raise GradCAMError(f"Model '{entry.model_id}' is unavailable: {reason}")

    if not isinstance(image_batch, np.ndarray):
        raise GradCAMError("image_batch must be a numpy array.")
    if image_batch.shape != (1, 224, 224, 3):
        raise GradCAMError(
            f"image_batch must have shape (1, 224, 224, 3), got {image_batch.shape}."
        )
    if image_batch.dtype != np.float32:
        image_batch = image_batch.astype(np.float32)
    if not np.isfinite(image_batch).all():
        raise GradCAMError("image_batch contains non-finite values.")

    if not isinstance(original_rgb, np.ndarray):
        raise GradCAMError("original_rgb must be a numpy array.")
    if original_rgb.ndim != 3 or original_rgb.shape[2] != 3:
        raise GradCAMError(f"original_rgb must have shape (H, W, 3), got {original_rgb.shape}.")
    if original_rgb.dtype != np.uint8:
        original_rgb = np.clip(original_rgb, 0.0, 255.0).astype(np.uint8)

    alpha_f = float(alpha)
    if not np.isfinite(alpha_f) or alpha_f < 0.0 or alpha_f > 1.0:
        raise GradCAMError("alpha must be a finite number between 0 and 1.")

    candidates = _resolve_target_layers(entry.model_id)
    errors: list[str] = []
    last_exc: Optional[Exception] = None

    for target_layer_name in candidates:
        try:
            return _compute_gradcam_for_layer(
                tf=tf,
                entry=entry,
                image_batch=image_batch,
                original_rgb=original_rgb,
                alpha=alpha_f,
                classification_threshold=classification_threshold,
                target_layer_name=target_layer_name,
            )
        except GradCAMError as exc:
            errors.append(f"{target_layer_name}: {exc}")
            last_exc = exc
            logger.warning(
                "Grad-CAM failed for model '%s' target '%s': %s",
                entry.model_id,
                target_layer_name,
                exc,
            )
            continue

    detail = "; ".join(errors) if errors else "no target layers attempted"
    raise GradCAMError(
        f"Grad-CAM could not be computed for model '{entry.model_id}'. Attempts: {detail}"
    ) from last_exc


def _compute_gradcam_for_layer(
    *,
    tf: Any,
    entry: LoadedModel,
    image_batch: np.ndarray,
    original_rgb: np.ndarray,
    alpha: float,
    classification_threshold: float,
    target_layer_name: str,
) -> GradCAMResult:
    import time

    grad_model, resolved_layer = _build_grad_model(entry.model, entry.model_id, target_layer_name)

    start = time.perf_counter()
    # Ensure tensor is float32.
    x = tf.cast(image_batch, tf.float32)

    with tf.GradientTape() as tape:
        conv_outputs, predictions = grad_model(x, training=False)
        if conv_outputs is None:
            raise GradCAMError(
                f"Target layer '{resolved_layer}' produced no activations for model '{entry.model_id}'."
            )
        tape.watch(conv_outputs)
        # predictions shape (1,1) sigmoid P(Crack)
        if predictions is None:
            raise GradCAMError(f"Model '{entry.model_id}' produced no prediction during Grad-CAM.")
        loss = predictions[:, 0]

    grads = tape.gradient(loss, conv_outputs)
    if grads is None:
        raise GradCAMError(
            f"Gradients are None for model '{entry.model_id}' target layer '{resolved_layer}'. "
            "The target layer may be disconnected from the prediction output."
        )

    conv_outputs_np = conv_outputs.numpy().astype(np.float32)
    grads_np = grads.numpy().astype(np.float32)
    preds_np = predictions.numpy().astype(np.float32)

    if conv_outputs_np.ndim != 4 or conv_outputs_np.shape[0] != 1:
        raise GradCAMError(
            f"Unexpected conv output shape {conv_outputs_np.shape} for layer '{resolved_layer}'."
        )
    if grads_np.shape != conv_outputs_np.shape:
        raise GradCAMError(
            f"Gradient shape {grads_np.shape} does not match conv output shape {conv_outputs_np.shape}."
        )
    if preds_np.shape != (1, 1):
        raise GradCAMError(f"Unexpected prediction shape {preds_np.shape} during Grad-CAM.")

    if not np.isfinite(preds_np).all():
        raise GradCAMError("Model prediction is non-finite during Grad-CAM.")
    if not np.isfinite(grads_np).all():
        # Treat as unusable - do not fabricate.
        raise GradCAMError(
            f"Gradients contain NaN/Inf for model '{entry.model_id}' target layer '{resolved_layer}'."
        )
    if not np.isfinite(conv_outputs_np).all():
        raise GradCAMError(
            f"Conv activations contain NaN/Inf for model '{entry.model_id}' target layer '{resolved_layer}'."
        )

    # Global-average-pool gradients over spatial dims -> channel weights.
    weights = np.mean(grads_np[0], axis=(0, 1), dtype=np.float32)  # (C,)
    if not np.isfinite(weights).all():
        raise GradCAMError("Grad-CAM channel weights contain NaN/Inf.")

    # Handle zero-gradient case explicitly.
    if float(np.max(np.abs(weights))) <= 0.0:
        # A true zero-gradient CAM is not informative. Surface as a clear error
        # rather than returning a fake "explanation".
        raise GradCAMError(
            f"Gradients are zero for model '{entry.model_id}' target layer '{resolved_layer}'; "
            "cannot produce a meaningful Grad-CAM explanation."
        )

    cam = np.sum(conv_outputs_np[0] * weights.reshape((1, 1, -1)), axis=-1, dtype=np.float32)
    cam = _normalize_heatmap(cam)

    if not np.isfinite(cam).all():
        raise GradCAMError("Normalized Grad-CAM contains NaN/Inf.")
    if float(cam.max()) <= 0.0:
        # After ReLU/normalization there is no positive signal.
        raise GradCAMError(
            f"Grad-CAM produced no positive activation for model '{entry.model_id}' target layer '{resolved_layer}'."
        )

    orig_h, orig_w = original_rgb.shape[:2]
    heatmap_resized = _resize_heatmap(cam, width=orig_w, height=orig_h)

    heatmap_rgb = _jet_colormap(heatmap_resized)
    overlay_rgb = _make_overlay(original_rgb, heatmap_resized, alpha=alpha)

    p_crack = float(np.clip(preds_np.squeeze(), 0.0, 1.0))
    p_no_crack = 1.0 - p_crack
    predicted_class = "Crack" if p_crack >= float(classification_threshold) else "No Crack"

    elapsed_ms = (time.perf_counter() - start) * 1000.0

    return GradCAMResult(
        model_id=entry.model_id,
        model_name=entry.name,
        target_layer=resolved_layer,
        heatmap_png_base64=_encode_png_base64(heatmap_rgb),
        overlay_png_base64=_encode_png_base64(overlay_rgb),
        predicted_class=predicted_class,
        p_crack=p_crack,
        p_no_crack=p_no_crack,
        gradcam_time_ms=elapsed_ms,
    )
