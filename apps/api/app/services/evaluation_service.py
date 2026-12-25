import math
import jiwer
from app.services.transcription_service import normalize_text


def calculate_wer(reference: str, hypothesis: str) -> float:
    return float(jiwer.wer(normalize_text(reference), normalize_text(hypothesis)))


def calculate_cer(reference: str, hypothesis: str) -> float:
    return float(jiwer.cer(normalize_text(reference), normalize_text(hypothesis)))


def calculate_rtf(runtime_seconds: float | None, duration_seconds: float | None) -> float | None:
    if runtime_seconds is None or duration_seconds is None or duration_seconds <= 0:
        return None
    if not math.isfinite(runtime_seconds) or not math.isfinite(duration_seconds) or runtime_seconds < 0:
        raise ValueError("Runtime and duration must be finite and non-negative.")
    return runtime_seconds / duration_seconds
