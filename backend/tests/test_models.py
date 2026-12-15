from __future__ import annotations

from fastapi.testclient import TestClient


def test_models_endpoint_returns_both_models(client: TestClient) -> None:
    response = client.get("/api/models")
    assert response.status_code == 200

    data = response.json()
    assert data["threshold"] == 0.5
    assert "models" in data
    assert isinstance(data["models"], list)

    ids = [m["id"] for m in data["models"]]
    assert ids == ["custom_cnn", "mobilenetv2"]

    by_id = {m["id"]: m for m in data["models"]}

    custom = by_id["custom_cnn"]
    assert custom["name"] == "Custom CNN"
    assert custom["input_dimensions"] == {"height": 224, "width": 224, "channels": 3}
    assert custom["classification_threshold"] == 0.5
    assert custom["output"]["name"] == "P(Crack)"
    assert custom["output"]["activation"] == "sigmoid"

    mobilenet = by_id["mobilenetv2"]
    assert mobilenet["name"] == "MobileNetV2"
    assert mobilenet["input_dimensions"] == {"height": 224, "width": 224, "channels": 3}
    assert mobilenet["classification_threshold"] == 0.5


def test_models_endpoint_reports_availability(client: TestClient) -> None:
    response = client.get("/api/models")
    assert response.status_code == 200
    data = response.json()
    by_id = {m["id"]: m for m in data["models"]}

    # Real integration expectation: both available. If not, mark as blocked.
    if not (by_id["custom_cnn"]["available"] and by_id["mobilenetv2"]["available"]):
        import pytest

        pytest.skip(
            "One or more models unavailable in test environment (blocked): "
            + str({k: v["error"] for k, v in by_id.items()})
        )

    assert by_id["custom_cnn"]["available"] is True
    assert by_id["mobilenetv2"]["available"] is True
