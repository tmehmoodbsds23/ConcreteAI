from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_ROOT / ".env", PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ConcreteAI Backend"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    # Model configuration
    custom_cnn_path: Path = Field(default=PROJECT_ROOT / "custom_cnn.keras")
    mobilenetv2_path: Path = Field(default=PROJECT_ROOT / "mobilenetv2.keras")
    classification_threshold: float = 0.5
    input_width: int = 224
    input_height: int = 224

    # Upload limits
    max_upload_mb: int = 10

    # CORS (comma-separated origins, or "*")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Local persistence (Phase 5)
    storage_dir: Path = Field(default=PROJECT_ROOT / "storage")
    history_db_path: Path = Field(default=PROJECT_ROOT / "storage" / "concreteai.db")

    @field_validator("classification_threshold")
    @classmethod
    def validate_threshold(cls, value: float) -> float:
        if not 0.0 < value < 1.0:
            raise ValueError("classification_threshold must be between 0 and 1 (exclusive)")
        return value

    @field_validator("max_upload_mb")
    @classmethod
    def validate_max_upload(cls, value: int) -> int:
        if value < 1:
            raise ValueError("max_upload_mb must be >= 1")
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        raw = self.cors_origins.strip()
        if raw == "*":
            return ["*"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def model_paths(self) -> dict[str, Path]:
        return {
            "custom_cnn": Path(self.custom_cnn_path),
            "mobilenetv2": Path(self.mobilenetv2_path),
        }

    @property
    def metrics_csv_path(self) -> Path:
        return PROJECT_ROOT / "model_comparison.csv"

    @property
    def metadata_path(self) -> Path:
        return PROJECT_ROOT / "metadata.json"

    @property
    def uploads_dir(self) -> Path:
        return Path(self.storage_dir) / "uploads"

    @property
    def gradcam_dir(self) -> Path:
        return Path(self.storage_dir) / "gradcam"

    @property
    def reports_dir(self) -> Path:
        return Path(self.storage_dir) / "reports"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
