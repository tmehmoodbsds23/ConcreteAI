from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure the `backend` directory is on sys.path so `import app...` works when
# tests are run from the backend folder.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    """Real TestClient that runs app lifespan (loads actual models)."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def sample_image_path(project_root: Path) -> Path:
    """Use an existing project PNG as a valid image for endpoint smoke tests.

    No concrete sample images are stored in the repository; this plot PNG is a
    real, valid image that exercises the full upload/preprocess/predict path.
    """
    candidate = project_root / "model_comparison.png"
    if not candidate.exists():
        pytest.skip("No suitable sample image found in project root (blocked).")
    return candidate
