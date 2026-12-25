from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Job(Base):
    __tablename__ = "transcription_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    original_filename: Mapped[str]
    stored_filename: Mapped[str]
    media_type: Mapped[str]
    status: Mapped[str] = mapped_column(default="uploaded", index=True)
    stage: Mapped[str] = mapped_column(default="uploaded")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    duration_seconds: Mapped[float | None]
    runtime_seconds: Mapped[float | None]
    detected_language: Mapped[str | None]
    model_name: Mapped[str]
    language_configuration: Mapped[str]
    device: Mapped[str]
    compute_type: Mapped[str]
    vad_enabled: Mapped[bool]
    error_message: Mapped[str | None] = mapped_column(Text)
    audio_path: Mapped[str | None]
    source_path: Mapped[str]
    runtime_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    segments: Mapped[list["Segment"]] = relationship(back_populates="job", cascade="all, delete-orphan", order_by="Segment.segment_index")


class Segment(Base):
    __tablename__ = "transcript_segments"
    __table_args__ = (UniqueConstraint("job_id", "segment_index"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("transcription_jobs.id", ondelete="CASCADE"), index=True)
    segment_index: Mapped[int]
    start_seconds: Mapped[float]
    end_seconds: Mapped[float]
    original_text: Mapped[str] = mapped_column(Text)
    corrected_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)
    job: Mapped[Job] = relationship(back_populates="segments")
