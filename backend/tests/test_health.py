from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_endpoint_returns_status(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["app_name"] == "ConcreteAI Backend"
    assert "version" in data
    assert data["status"] in {"ok", "degraded"}
    assert isinstance(data["models_loaded"], bool)
    assert isinstance(data["model_status"], dict)
    assert "custom_cnn" in data["model_status"]
    assert "mobilenetv2" in data["model_status"]


def test_health_reports_loaded_models_when_available(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()

    # If models are present in this environment, they should load.
    # If not, this test is blocked rather than faking success.
    if not data["models_loaded"]:
        import pytest

        pytest.skip(
            f"Models not loaded in test environment (blocked): {data['model_status']}"
        )

    assert data["status"] == "ok"
    assert data["model_status"]["custom_cnn"] == "loaded"
    assert data["model_status"]["mobilenetv2"] == "loaded"
