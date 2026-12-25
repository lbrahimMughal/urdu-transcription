from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    app_env: str = "development"
    data_dir: Path = ROOT / "data"
    database_url: str = ""
    max_upload_mb: int = Field(200, ge=1, le=2000)
    max_duration_minutes: int = Field(60, ge=1, le=240)
    max_pending_jobs: int = Field(20, ge=1, le=100)
    whisper_model: Literal["tiny", "base", "small", "medium", "large-v3"] = "small"
    whisper_language: str = "ur"
    whisper_device: Literal["auto", "cpu", "cuda"] = "auto"
    whisper_compute_type: str = "auto"
    whisper_beam_size: int = Field(5, ge=1, le=20)
    whisper_cpu_threads: int = Field(4, ge=1, le=64)
    enable_vad: bool = True
    vad_threshold: float = Field(0.5, gt=0, lt=1)
    vad_min_speech_ms: int = Field(250, ge=0, le=2000)
    frontend_origin: str = "http://localhost:3000"
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    model_cache_dir: str = ""

    @field_validator("data_dir", mode="after")
    @classmethod
    def absolute_data_dir(cls, value: Path) -> Path:
        return (ROOT / value).resolve() if not value.is_absolute() else value.resolve()

    @property
    def db_url(self) -> str:
        if not self.database_url:
            return f"sqlite:///{(self.data_dir / 'app.db').as_posix()}"
        if self.database_url.startswith("sqlite:///"):
            path = Path(self.database_url.removeprefix("sqlite:///"))
            if not path.is_absolute() and str(path) != ":memory:":
                return f"sqlite:///{(ROOT / path).resolve().as_posix()}"
        return self.database_url

    @property
    def model_cache(self) -> Path:
        return (ROOT / self.model_cache_dir).resolve() if self.model_cache_dir else self.data_dir / "models"
