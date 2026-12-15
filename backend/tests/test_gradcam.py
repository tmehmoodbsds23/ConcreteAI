from __future__ import annotations

import base64
import io
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture()
def gradcam_image_path(tmp_path: Path) -> Path:
    """Create a deterministic valid RGB image for real Grad-CAM integration tests.

    The project repository does not include concrete surface images. This synthetic
    textured image is a valid upload and exercises the real model + real Grad-CAM
    gradient path (no fake gradients).
    """
    rng = np.random.RandomState(42)
    # Start with a mild textured surface so predictions are not sigmoid-saturated.
    img = np.full((320, 320, 3), 140, dtype=np.uint8)
    img[::20, :, :] = 90
    img[:, ::20, :] = 90
    noise = rng.randint(-25, 26, size=img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    path = tmp_path / "concrete_sample.png"
    Image.fromarray(img, mode="RGB").save(path, format="PNG")
    return path


def _require_models_loaded(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    data = health.json()
    if not data.get("models_loaded"):
        pytest.skip(f"Models not loaded in test environment (blocked): {data.get('model_status')}")


def _decode_png_base64(data: str) -> tuple[bytes, Image.Image]:
    raw = base64.b64decode(data.encode("ascii"), validate=True)
    with Image.open(io.BytesIO(raw)) as img:
        img.load()
        return raw, img.copy()


def _assert_gradcam_response_shape(data: dict, *, model_id: str, filename: str) -> None:
    assert data["filename"] == filename
    assert data["model_id"] == model_id
    assert data["model_name"] in {"Custom CNN", "MobileNetV2"}
    assert data["predicted_class"] in {"Crack", "No Crack"}
    assert isinstance(data["p_crack"], float)
    assert isinstance(data["p_no_crack"], float)
    assert 0.0 <= data["p_crack"] <= 1.0
    assert 0.0 <= data["p_no_crack"] <= 1.0
    assert abs((data["p_crack"] + data["p_no_crack"]) - 1.0) < 1e-6
    assert isinstance(data["target_layer"], str) and data["target_layer"]
    assert isinstance(data["heatmap_png_base64"], str) and data["heatmap_png_base64"]
    assert isinstance(data["overlay_png_base64"], str) and data["overlay_png_base64"]
    assert isinstance(data["processing_time_ms"], float)
    assert data["processing_time_ms"] >= 0.0


def _assert_valid_png_base64(data: str) -> Image.Image:
    raw, img = _decode_png_base64(data)
    # PNG signature
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")
    assert img.size[0] > 0 and img.size[1] > 0
    # Ensure it can be re-encoded as PNG (confirms valid image payload).
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    assert buf.getvalue().startswith(b"\x89PNG\r\n\x1a\n")
    return img


def test_gradcam_custom_cnn_valid_image_returns_real_explanation(
    client: TestClient, gradcam_image_path: Path
) -> None:
    """Integration test using the actual trained Custom CNN model (real gradients)."""
    _require_models_loaded(client)

    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 200

    data = response.json()
    _assert_gradcam_response_shape(data, model_id="custom_cnn", filename=gradcam_image_path.name)
    assert data["model_name"] == "Custom CNN"
    assert data["target_layer"] in {"conv2d_7", "activation_3", "conv2d_5"}

    heatmap = _assert_valid_png_base64(data["heatmap_png_base64"])
    overlay = _assert_valid_png_base64(data["overlay_png_base64"])

    with Image.open(gradcam_image_path) as src:
        expected_size = src.convert("RGB").size
    assert heatmap.size == expected_size
    assert overlay.size == expected_size


def test_gradcam_mobilenetv2_valid_image_returns_real_explanation(
    client: TestClient, gradcam_image_path: Path
) -> None:
    """Integration test using the actual trained MobileNetV2 model (real gradients)."""
    _require_models_loaded(client)

    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "mobilenetv2"},
    )
    assert response.status_code == 200

    data = response.json()
    _assert_gradcam_response_shape(data, model_id="mobilenetv2", filename=gradcam_image_path.name)
    assert data["model_name"] == "MobileNetV2"
    assert data["target_layer"] == "out_relu"

    heatmap = _assert_valid_png_base64(data["heatmap_png_base64"])
    overlay = _assert_valid_png_base64(data["overlay_png_base64"])

    with Image.open(gradcam_image_path) as src:
        expected_size = src.convert("RGB").size
    assert heatmap.size == expected_size
    assert overlay.size == expected_size


def test_gradcam_rejects_invalid_alpha(client: TestClient, gradcam_image_path: Path) -> None:
    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn", "alpha": "1.5"},
    )
    assert response.status_code == 400
    assert "alpha" in response.json()["detail"].lower()


def test_gradcam_rejects_non_numeric_alpha(client: TestClient, gradcam_image_path: Path) -> None:
    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn", "alpha": "abc"},
    )
    assert response.status_code in {400, 422}
    assert "alpha" in str(response.json()).lower()


def test_gradcam_rejects_invalid_upload(client: TestClient) -> None:
    response = client.post(
        "/api/gradcam",
        files={"file": ("notes.txt", b"this is not an image", "text/plain")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_gradcam_rejects_corrupted_image(client: TestClient) -> None:
    corrupted_png = b"\x89PNG\r\n\x1a\n" + b"not-a-real-png"
    response = client.post(
        "/api/gradcam",
        files={"file": ("corrupted.png", corrupted_png, "image/png")},
        data={"model": "mobilenetv2"},
    )
    assert response.status_code == 400
    detail = response.json()["detail"].lower()
    assert "corrupted" in detail or "valid" in detail or "could not read" in detail


def test_gradcam_rejects_unsupported_model(client: TestClient, gradcam_image_path: Path) -> None:
    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "unknown_model"},
    )
    # FastAPI/Literal validation may return 422; our explicit guard would return 400.
    assert response.status_code in {400, 422}
    body = response.json()
    assert "detail" in body


def test_gradcam_missing_target_layer_returns_clear_error(
    client: TestClient, gradcam_image_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Error-handling test: missing target layer must produce a clear error (not a fake heatmap)."""
    _require_models_loaded(client)
    import app.services.gradcam_service as gradcam_service

    monkeypatch.setitem(gradcam_service.TARGET_LAYERS, "custom_cnn", ["definitely_missing_layer"])

    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "custom_cnn" in detail
    assert "definitely_missing_layer" in detail or "not found" in detail.lower()


def test_gradcam_zero_gradient_returns_clear_error(
    client: TestClient, gradcam_image_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Error-handling test: zero gradients must not produce a fake explanation."""
    _require_models_loaded(client)
    import tensorflow as tf

    real_gradient = tf.GradientTape.gradient

    def zero_gradient(self, target, sources, **kwargs):  # noqa: ANN001
        grad = real_gradient(self, target, sources, **kwargs)
        if grad is None:
            return grad
        return tf.zeros_like(grad)

    monkeypatch.setattr(tf.GradientTape, "gradient", zero_gradient)

    image_bytes = gradcam_image_path.read_bytes()
    response = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 422
    detail = response.json()["detail"].lower()
    assert "zero" in detail or "gradient" in detail


def test_gradcam_error_isolation_one_model_failure_does_not_break_other(
    client: TestClient, gradcam_image_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If one model's Grad-CAM fails, the other model must still work."""
    _require_models_loaded(client)
    import app.services.gradcam_service as gradcam_service

    # Break only mobilenetv2.
    monkeypatch.setitem(gradcam_service.TARGET_LAYERS, "mobilenetv2", ["missing_mobilenet_layer"])

    image_bytes = gradcam_image_path.read_bytes()

    # MobileNetV2 should fail clearly.
    bad = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "mobilenetv2"},
    )
    assert bad.status_code == 422
    bad_detail = bad.json()["detail"]
    assert "mobilenetv2" in bad_detail

    # Custom CNN must still succeed (real model, real gradients).
    ok = client.post(
        "/api/gradcam",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert ok.status_code == 200
    ok_data = ok.json()
    assert ok_data["model_id"] == "custom_cnn"
    assert ok_data["target_layer"] in {"conv2d_7", "activation_3", "conv2d_5"}
    _assert_valid_png_base64(ok_data["heatmap_png_base64"])
    _assert_valid_png_base64(ok_data["overlay_png_base64"])

    # And the normal prediction endpoint must still work.
    pred = client.post(
        "/api/predict",
        files={"file": (gradcam_image_path.name, image_bytes, "image/png")},
        data={"model": "both"},
    )
    assert pred.status_code == 200
    pred_data = pred.json()
    assert len(pred_data["results"]) == 2

