import json
from typing import Literal

from app.db.models import Job, Segment
from app.exports.timestamps import format_srt_timestamp, format_timestamp
from app.schemas.jobs import JobResponse

ExportFormat = Literal["txt", "srt", "json"]


def generate_export(job: Job, segments: list[Segment], format: ExportFormat) -> bytes:
    segments = sorted(segments, key=lambda segment: segment.segment_index)
    if format == "json":
        content = json.dumps({"job": JobResponse.model_validate(job).model_dump(mode="json"), "segments": [
            {"index": segment.segment_index, "start": segment.start_seconds, "end": segment.end_seconds,
             "original_text": segment.original_text, "corrected_text": segment.corrected_text} for segment in segments
        ]}, ensure_ascii=False, indent=2)
    elif format == "srt":
        entries = []
        for index, segment in enumerate(segments, 1):
            # A one-millisecond minimum remains valid after SRT timestamp rounding.
            start = format_srt_timestamp(segment.start_seconds)
            end = format_srt_timestamp(max(segment.end_seconds, segment.start_seconds + .001))
            text = "\n".join(line.strip() for line in segment.corrected_text.replace("\r\n", "\n").replace("\r", "\n").splitlines() if line.strip())
            if text:
                entries.append(f"{len(entries) + 1}\n{start} --> {end}\n{text}")
        content = "\n\n".join(entries) + "\n"
    else:
        lines = ["Urdu Transcription Software", f"File: {job.original_filename}", ""]
        for segment in segments:
            lines.extend([f"[{format_timestamp(segment.start_seconds)} - {format_timestamp(segment.end_seconds)}]", segment.corrected_text, ""])
        content = "\n".join(lines)
    return content.encode("utf-8")
