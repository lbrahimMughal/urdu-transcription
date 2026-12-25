import math
import re

from app.transcription.base import TranscriptSegment


def normalize_text(text: str) -> str:
    """Whitespace only; preserve letters, punctuation, script, and Latin terms."""
    return re.sub(r"\s+", " ", text).strip()


def order_segments(segments: list[TranscriptSegment], duration: float) -> list[TranscriptSegment]:
    result: list[TranscriptSegment] = []
    previous_end = 0.0
    for segment in sorted(segments, key=lambda item: item.start):
        if not math.isfinite(segment.start) or not math.isfinite(segment.end):
            continue
        start = min(duration, max(0.0, previous_end, segment.start))
        end = min(duration, max(0.0, segment.end))
        if start < end and normalize_text(segment.text):
            result.append(TranscriptSegment(start, end, segment.text))
            previous_end = end
    return result
