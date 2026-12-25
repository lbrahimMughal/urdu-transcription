from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    language: str
    segments: list[TranscriptSegment]
    metadata: dict = field(default_factory=dict)


class TranscriptionEngine(Protocol):
    def transcribe(self, audio_path: Path) -> TranscriptionResult: ...
