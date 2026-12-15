from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _require_models_loaded(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    data = health.json()
    if not data.get("models_loaded"):
        pytest.skip(f"Models not loaded in test environment (blocked): {data.get('model_status')}")


def _assert_prediction_result_shape(result: dict) -> None:
    assert result["model_id"] in {"custom_cnn", "mobilenetv2"}
    assert isinstance(result["model_name"], str) and result["model_name"]
    assert result["predicted_class"] in {"Crack", "No Crack"}
    assert isinstance(result["p_crack"], float)
    assert isinstance(result["p_no_crack"], float)
    assert isinstance(result["confidence"], float)
    assert isinstance(result["inference_time_ms"], float)
    assert 0.0 <= result["p_crack"] <= 1.0
    assert 0.0 <= result["p_no_crack"] <= 1.0
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["inference_time_ms"] >= 0.0
    # Consistency checks
    assert abs((result["p_crack"] + result["p_no_crack"]) - 1.0) < 1e-6
    if result["predicted_class"] == "Crack":
        assert result["p_crack"] >= 0.5
        assert abs(result["confidence"] - result["p_crack"]) < 1e-6
    else:
        assert result["p_crack"] < 0.5
        assert abs(result["confidence"] - result["p_no_crack"]) < 1e-6


def test_predict_rejects_invalid_file_upload(client: TestClient) -> None:
    response = client.post(
        "/api/predict",
        files={"file": ("notes.txt", b"this is not an image", "text/plain")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "Unsupported" in body["detail"] or "valid image" in body["detail"]


def test_predict_rejects_unsupported_image_format(client: TestClient) -> None:
    # BMP is not an accepted format for this API.
    bmp_header = b"BM" + b"\x00" * 64
    response = client.post(
        "/api/predict",
        files={"file": ("sample.bmp", bmp_header, "image/bmp")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 400
    body = response.json()
    assert "detail" in body


def test_predict_rejects_corrupted_image(client: TestClient) -> None:
    corrupted_png = b"\x89PNG\r\n\x1a\n" + b"not-a-real-png"
    response = client.post(
        "/api/predict",
        files={"file": ("corrupted.png", corrupted_png, "image/png")},
        data={"model": "mobilenetv2"},
    )
    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "corrupted" in body["detail"].lower() or "valid" in body["detail"].lower()


def test_predict_single_model_returns_expected_structure(
    client: TestClient, sample_image_path: Path
) -> None:
    _require_models_loaded(client)

    image_bytes = sample_image_path.read_bytes()
    response = client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert response.status_code == 200

    data = response.json()
    assert data["filename"] == sample_image_path.name
    assert data["selected_model"] == "custom_cnn"
    assert isinstance(data["image_dimensions"]["width"], int)
    assert isinstance(data["image_dimensions"]["height"], int)
    assert data["image_dimensions"]["width"] > 0
    assert data["image_dimensions"]["height"] > 0

    assert isinstance(data["results"], list)
    assert len(data["results"]) == 1

    result = data["results"][0]
    assert result["model_id"] == "custom_cnn"
    assert result["model_name"] == "Custom CNN"
    _assert_prediction_result_shape(result)


def test_predict_both_models_returns_separate_results(
    client: TestClient, sample_image_path: Path
) -> None:
    _require_models_loaded(client)

    image_bytes = sample_image_path.read_bytes()
    response = client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "both"},
    )
    assert response.status_code == 200

    data = response.json()
    assert data["filename"] == sample_image_path.name
    assert data["selected_model"] == "both"
    assert isinstance(data["results"], list)
    assert len(data["results"]) == 2

    ids = [r["model_id"] for r in data["results"]]
    assert ids == ["custom_cnn", "mobilenetv2"]

    names = [r["model_name"] for r in data["results"]]
    assert names == ["Custom CNN", "MobileNetV2"]

    for result in data["results"]:
        _assert_prediction_result_shape(result)
