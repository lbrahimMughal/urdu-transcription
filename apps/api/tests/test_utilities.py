from pathlib import Path
import pytest

from app.exports.timestamps import format_srt_timestamp, format_timestamp
from app.services.evaluation_service import calculate_cer, calculate_rtf, calculate_wer
from app.services.storage import contained_path, sanitize_filename
from app.services.transcription_service import normalize_text, order_segments
from app.transcription.base import TranscriptSegment


@pytest.mark.parametrize("value,expected", [(0, "00:00:00"), (65.2, "00:01:05"), (3661, "01:01:01")])
def test_timestamp(value, expected):
    assert format_timestamp(value) == expected


@pytest.mark.parametrize("value,expected", [(0, "00:00:00,000"), (9.25, "00:00:09,250"), (59.9996, "00:01:00,000"), (3600.123, "01:00:00,123")])
def test_srt_timestamp(value, expected):
    assert format_srt_timestamp(value) == expected


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_bad_timestamp(value):
    with pytest.raises(ValueError):
        format_srt_timestamp(value)


def test_safe_normalization():
    assert normalize_text("  آج\r\n machine   learning  ") == "آج machine learning"


def test_metrics():
    assert calculate_wer("one two three four", "one two five four") == .25
    assert calculate_cer("abcd", "abXd") == .25
    assert calculate_wer("اردو زبان", "اردو زبان") == 0
    assert calculate_cer("اردو", "اردو") == 0
    assert calculate_rtf(30, 60) == .5
    assert calculate_rtf(1, 0) is None
    assert calculate_rtf(None, 60) is None


def test_empty_reference():
    assert calculate_wer("", "") == 0
    assert calculate_wer("", "one two") == 2
    assert calculate_cer("", "ab") == 2


def test_segment_ordering():
    segments = order_segments([TranscriptSegment(5, 12, "two"), TranscriptSegment(-2, 4, "one"), TranscriptSegment(3, 3, "bad"), TranscriptSegment(9, 15, "three")], 10)
    assert [(segment.start, segment.end) for segment in segments] == [(0, 4), (5, 10)]


@pytest.mark.parametrize("filename,expected", [("../../file.mp3", "file.mp3"), ("C:\\private\\file.wav", "file.wav"), ("آواز.mp3", "آواز.mp3"), ("bad\x00name.mp3", "bad_name.mp3")])
def test_filename_sanitization(filename, expected):
    assert sanitize_filename(filename) == expected


def test_path_containment(tmp_path):
    assert contained_path(tmp_path, "uploads/file.wav") == tmp_path / "uploads/file.wav"
    with pytest.raises(ValueError):
        contained_path(tmp_path, "../outside.wav")
    with pytest.raises(ValueError):
        contained_path(tmp_path, str(tmp_path.parent / "outside.wav"))
