from __future__ import annotations

from fastapi.testclient import TestClient


def test_metrics_endpoint_returns_csv_metrics(client: TestClient) -> None:
    response = client.get("/api/metrics")
    assert response.status_code == 200

    data = response.json()
    assert data["source"] == "model_comparison.csv"
    assert isinstance(data["metrics"], list)
    assert len(data["metrics"]) == 2

    by_name = {row["model"]: row for row in data["metrics"]}
    assert "Custom CNN" in by_name
    assert "MobileNetV2" in by_name

    custom = by_name["Custom CNN"]
    mobilenet = by_name["MobileNetV2"]

    # Assert actual CSV values (not invented).
    assert custom["accuracy"] == 0.9981666666666666
    assert custom["precision"] == 0.9976689976689976
    assert custom["recall"] == 0.9986666666666667
    assert custom["f1_score"] == 0.998167582875229
    assert custom["roc_auc"] == 0.9999652222222222

    assert mobilenet["accuracy"] == 0.9983333333333333
    assert mobilenet["precision"] == 0.9976697736351531
    assert mobilenet["recall"] == 0.999
    assert mobilenet["f1_score"] == 0.9983344437041972
    assert mobilenet["roc_auc"] == 0.999987
