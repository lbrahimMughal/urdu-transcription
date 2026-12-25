from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_serializer

JobStatus = Literal["uploaded", "queued", "processing", "completed", "failed", "silent"]


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    original_filename: str
    media_type: str
    status: JobStatus
    stage: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    runtime_seconds: float | None
    detected_language: str | None
    model_name: str
    language_configuration: str
    device: str
    compute_type: str
    vad_enabled: bool
    error_message: str | None
    runtime_metadata: dict

    @field_serializer("created_at", "started_at", "completed_at")
    def serialize_date(self, value: datetime | None):
        return value.replace(tzinfo=timezone.utc).isoformat() if value else None


class SegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    segment_index: int
    start_seconds: float
    end_seconds: float
    original_text: str
    corrected_text: str
    updated_at: datetime


class SegmentEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    corrected_text: str = Field(max_length=20000)
