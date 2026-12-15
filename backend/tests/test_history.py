from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.history_service import create_analysis, get_analysis, init_db
from app.services.storage_service import ensure_storage_dirs


def _require_models_loaded(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    data = health.json()
    if not data.get("models_loaded"):
        pytest.skip(f"Models not loaded in test environment (blocked): {data.get('model_status')}")


def _make_test_settings(tmp_path: Path) -> Settings:
    storage_dir = tmp_path / "storage"
    return Settings(
        storage_dir=storage_dir,
        history_db_path=storage_dir / "concreteai.db",
        # keep model paths/defaults from env/default config by not overriding
    )


@pytest.fixture()
def isolated_client(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Reuse the real loaded app but isolate history storage to a temp directory."""
    settings = _make_test_settings(tmp_path)
    ensure_storage_dirs(settings)
    init_db(settings)
    # Patch get_settings in modules that imported it directly.
    monkeypatch.setattr("app.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.predict.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.gradcam.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.history.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.health.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.models.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.routes.metrics.get_settings", lambda: settings)
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    # Also update app state settings for any code reading from app.state.
    monkeypatch.setattr(client.app.state, "settings", settings, raising=False)
    return client


def test_successful_prediction_saves_history(isolated_client: TestClient, sample_image_path: Path, tmp_path: Path) -> None:
    _require_models_loaded(isolated_client)
    image_bytes = sample_image_path.read_bytes()
    resp = isolated_client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("analysis_id")
    analysis_id = data["analysis_id"]

    # History detail exists
    detail = isolated_client.get(f"/api/history/{analysis_id}")
    assert detail.status_code == 200
    h = detail.json()
    assert h["id"] == analysis_id
    assert h["filename"] == sample_image_path.name
    assert h["selected_model"] == "custom_cnn"
    assert len(h["results"]) == 1
    assert h["results"][0]["model_id"] == "custom_cnn"
    assert h["summary_predicted_class"] in {"Crack", "No Crack"}

    # Stored image file exists in isolated storage
    img_resp = isolated_client.get(f"/api/history/{analysis_id}/image")
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"] in {"image/png", "image/jpeg"}


def test_failed_prediction_does_not_save_successful_history(isolated_client: TestClient) -> None:
    # Invalid upload should fail before prediction and create no history record.
    before = isolated_client.get("/api/history")
    assert before.status_code == 200
    before_total = before.json()["total"]

    resp = isolated_client.post(
        "/api/predict",
        files={"file": ("notes.txt", b"this is not an image", "text/plain")},
        data={"model": "custom_cnn"},
    )
    assert resp.status_code == 400

    after = isolated_client.get("/api/history")
    assert after.status_code == 200
    assert after.json()["total"] == before_total


def test_history_pagination_and_filters(isolated_client: TestClient, sample_image_path: Path) -> None:
    _require_models_loaded(isolated_client)
    image_bytes = sample_image_path.read_bytes()

    before = isolated_client.get("/api/history", params={"page": 1, "page_size": 100}).json()["total"]

    # create 3 records
    for model in ("custom_cnn", "mobilenetv2", "both"):
        r = isolated_client.post(
            "/api/predict",
            files={"file": (sample_image_path.name, image_bytes, "image/png")},
            data={"model": model},
        )
        assert r.status_code == 200
        assert r.json()["analysis_id"]

    # pagination
    page1 = isolated_client.get("/api/history", params={"page": 1, "page_size": 2})
    assert page1.status_code == 200
    p1 = page1.json()
    assert p1["total"] == before + 3
    assert p1["page"] == 1
    assert p1["page_size"] == 2
    assert p1["total_pages"] >= 2
    assert len(p1["items"]) == 2
    # newest first
    assert p1["items"][0]["created_at"] >= p1["items"][1]["created_at"]

    page2 = isolated_client.get("/api/history", params={"page": 2, "page_size": 2})
    assert page2.status_code == 200
    assert len(page2.json()["items"]) >= 1

    # filter by model
    filtered = isolated_client.get("/api/history", params={"model": "custom_cnn"})
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) >= 1
    assert all(it["selected_model"] == "custom_cnn" for it in items)

    # filter by predicted class (value depends on model output; just ensure endpoint works)
    some_class = p1["items"][0]["summary_predicted_class"]
    by_class = isolated_client.get("/api/history", params={"predicted_class": some_class})
    assert by_class.status_code == 200
    assert all(it["summary_predicted_class"] == some_class for it in by_class.json()["items"])


def test_history_detail_and_delete(isolated_client: TestClient, sample_image_path: Path) -> None:
    _require_models_loaded(isolated_client)
    image_bytes = sample_image_path.read_bytes()
    r = isolated_client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "both"},
    )
    assert r.status_code == 200
    analysis_id = r.json()["analysis_id"]

    detail = isolated_client.get(f"/api/history/{analysis_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == analysis_id
    assert len(body["results"]) == 2
    assert body["has_gradcam"] is False

    # delete
    deleted = isolated_client.delete(f"/api/history/{analysis_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "id": analysis_id}

    # gone
    missing = isolated_client.get(f"/api/history/{analysis_id}")
    assert missing.status_code == 404

    missing_img = isolated_client.get(f"/api/history/{analysis_id}/image")
    assert missing_img.status_code == 404


def test_history_invalid_ids(isolated_client: TestClient) -> None:
    bad = isolated_client.get("/api/history/does-not-exist")
    assert bad.status_code == 404
    assert "not found" in bad.json()["detail"].lower()

    bad_del = isolated_client.delete("/api/history/does-not-exist")
    assert bad_del.status_code == 404

    bad_report = isolated_client.get("/api/history/does-not-exist/report")
    assert bad_report.status_code == 404


def test_missing_image_file_handled_gracefully(isolated_client: TestClient, sample_image_path: Path) -> None:
    _require_models_loaded(isolated_client)
    image_bytes = sample_image_path.read_bytes()
    r = isolated_client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert r.status_code == 200
    analysis_id = r.json()["analysis_id"]

    # Remove the stored file manually to simulate missing file.
    from app.core.config import get_settings
    settings = get_settings()
    record = get_analysis(settings, analysis_id)
    assert record is not None
    stored_path = (settings.storage_dir / record["stored_image_path"]).resolve()
    assert stored_path.exists()
    stored_path.unlink()

    img_resp = isolated_client.get(f"/api/history/{analysis_id}/image")
    assert img_resp.status_code == 404
    assert "missing" in img_resp.json()["detail"].lower()


def test_pdf_report_generation_and_download(isolated_client: TestClient, sample_image_path: Path) -> None:
    _require_models_loaded(isolated_client)
    image_bytes = sample_image_path.read_bytes()
    r = isolated_client.post(
        "/api/predict",
        files={"file": (sample_image_path.name, image_bytes, "image/png")},
        data={"model": "both"},
    )
    assert r.status_code == 200
    analysis_id = r.json()["analysis_id"]

    report = isolated_client.get(f"/api/history/{analysis_id}/report")
    assert report.status_code == 200
    assert report.headers["content-type"] == "application/pdf"
    assert "attachment;" in report.headers.get("content-disposition", "")
    assert report.content.startswith(b"%PDF")
    assert len(report.content) > 1000


def test_gradcam_attaches_to_history_and_report_includes_it(isolated_client: TestClient, tmp_path: Path) -> None:
    _require_models_loaded(isolated_client)
    # Use a deterministic textured image (same style as existing Grad-CAM tests) to avoid
    # saturated/zero-gradient cases that can occur with arbitrary plot images.
    import numpy as np
    from PIL import Image

    rng = np.random.RandomState(42)
    img = np.full((320, 320, 3), 140, dtype=np.uint8)
    img[::20, :, :] = 90
    img[:, ::20, :] = 90
    noise = rng.randint(-25, 26, size=img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    path = tmp_path / "concrete_sample.png"
    Image.fromarray(img, mode="RGB").save(path, format="PNG")
    image_bytes = path.read_bytes()
    filename = path.name

    pred = isolated_client.post(
        "/api/predict",
        files={"file": (filename, image_bytes, "image/png")},
        data={"model": "custom_cnn"},
    )
    assert pred.status_code == 200
    analysis_id = pred.json()["analysis_id"]

    cam = isolated_client.post(
        "/api/gradcam",
        files={"file": (filename, image_bytes, "image/png")},
        data={"model": "custom_cnn", "analysis_id": analysis_id},
    )
    assert cam.status_code == 200
    cam_body = cam.json()
    assert cam_body["analysis_id"] == analysis_id

    detail = isolated_client.get(f"/api/history/{analysis_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["has_gradcam"] is True
    assert len(body["gradcam"]) == 1
    assert body["gradcam"][0]["model_id"] == "custom_cnn"

    # stored gradcam images served
    heat = isolated_client.get(f"/api/history/{analysis_id}/gradcam/custom_cnn/heatmap")
    overlay = isolated_client.get(f"/api/history/{analysis_id}/gradcam/custom_cnn/overlay")
    assert heat.status_code == 200
    assert overlay.status_code == 200
    assert heat.headers["content-type"] == "image/png"

    report = isolated_client.get(f"/api/history/{analysis_id}/report")
    assert report.status_code == 200
    assert report.content.startswith(b"%PDF")


def test_history_persists_across_app_restart(tmp_path: Path, sample_image_path: Path) -> None:
    """Persistence is provided by SQLite file; restarting app should still read records."""
    settings = _make_test_settings(tmp_path)
    ensure_storage_dirs(settings)
    init_db(settings)

    # Simulate a saved record directly (no models needed)
    # Create a tiny fake image file
    img_path = settings.uploads_dir / "test.png"
    img_path.parent.mkdir(parents=True, exist_ok=True)
    img_path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    from app.services.storage_service import relative_to_storage

    record = create_analysis(
        settings,
        filename="test.png",
        stored_image_path=relative_to_storage(img_path, settings),
        image_width=10,
        image_height=10,
        selected_model="custom_cnn",
        results=[{
            "model_id": "custom_cnn",
            "model_name": "Custom CNN",
            "predicted_class": "Crack",
            "p_crack": 0.9,
            "p_no_crack": 0.1,
            "confidence": 0.9,
            "inference_time_ms": 1.2,
        }],
    )

    # "Restart": new DB connection/context reads same file
    init_db(settings)
    loaded = get_analysis(settings, record["id"])
    assert loaded is not None
    assert loaded["filename"] == "test.png"
    assert loaded["summary_predicted_class"] == "Crack"
    assert loaded["results"][0]["model_id"] == "custom_cnn"
