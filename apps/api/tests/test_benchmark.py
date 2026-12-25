import importlib.util
from pathlib import Path

from app.core.errors import ProcessingError
from app.transcription.base import TranscriptSegment, TranscriptionResult

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "benchmark.py"
SPEC = importlib.util.spec_from_file_location("benchmark_script", SCRIPT)
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)


class FailingAudio:
    """Test double for AudioService."""

    def probe_media(self, path):
        if path.name == "broken.wav":
            raise ProcessingError(f"Could not decode {path.name}.")

    def normalize_audio(self, source, target):
        pass

    def get_duration(self, path):
        return 4.0

    def detect_speech(self, path):
        return (True, 3.0)


class FakeEngine:
    """Test double for FasterWhisperEngine."""

    instances = []

    def __init__(self, settings):
        self.settings = settings
        self.device = "cpu"
        self.compute_type = "int8"
        self.calls = []
        FakeEngine.instances.append(self)

    def load(self):
        pass

    def transcribe(self, path):
        self.calls.append(path.name)
        if path.name == "clip-003.wav":
            raise ProcessingError("Transcription failed for secret.wav")
        text = {
            "clip-001.wav": "hello world",
            "clip-002.wav": "اردو زبان",
        }.get(path.name, "")
        language = "ur" if self.settings.whisper_language == "ur" else "en"
        return TranscriptionResult(language, [TranscriptSegment(0, 1, text)], {})


def make_clip(clip_id, reference, error=None, filename=None):
    name = filename or f"{clip_id}.wav"
    return {
        "id": clip_id,
        "filenames": sorted({name, f"{clip_id}.wav", f"{clip_id}.txt"}),
        "reference": reference,
        "audio_path": Path("/tmp") / f"{clip_id}.wav",
        "duration": 2.0,
        "speech": True,
        "speech_seconds": 2.0,
        "prepare_error": error,
    }


def make_runs(monkeypatch):
    clips = [
        make_clip("clip-001", "Hello, world!"),
        make_clip("clip-002", "اردو زبان۔"),
        make_clip("clip-003", "ignored reference", filename="secret.wav"),
        make_clip("clip-004", "many extra reference words here", error="Prepare failed for hidden.wav", filename="hidden.wav"),
    ]
    monkeypatch.setattr(benchmark, "FasterWhisperEngine", FakeEngine)
    FakeEngine.instances = []
    runs = {
        language: benchmark.run_language(language, "small", clips)
        for language in benchmark.LANGUAGES
    }
    return clips, runs


def test_normalize_scoring_text_removes_urdu_and_latin_punctuation_and_lowercases_latin():
    assert benchmark.normalize_scoring_text("آج Python، Machine Learning؟") == "آج python machine learning"
    assert benchmark.normalize_scoring_text("Hello, world! ۔") == "hello world"
    assert benchmark.normalize_scoring_text("اردو، زبان؛ سوال؟") == "اردو زبان سوال"


def test_prepare_clips_uses_clip_ids_and_redacts_filenames(tmp_path):
    pairs = []
    for name, reference in [("good.wav", "Hello world"), ("broken.wav", "Some words")]:
        audio_path = tmp_path / name
        reference_path = audio_path.with_suffix(".txt")
        reference_path.write_text(reference, encoding="utf-8")
        pairs.append((audio_path, reference_path))

    clips = benchmark.prepare_clips(pairs, FailingAudio(), tmp_path)

    assert [clip["id"] for clip in clips] == ["clip-001", "clip-002"]
    assert clips[0]["prepare_error"] is None
    assert clips[1]["prepare_error"] == "Could not decode clip-002."
    assert "broken.wav" not in clips[1]["prepare_error"]


def test_run_language_excludes_failed_clips_and_reports_both_scores(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    for language in benchmark.LANGUAGES:
        run = runs[language]
        assert run["clip_count"] == 4
        assert run["scored_clip_count"] == 2
        assert run["failed_clip_count"] == 2
        assert [clip["id"] for clip in run["failed_clips"]] == ["clip-003", "clip-004"]
        errors = " ".join(clip["error"] for clip in run["failed_clips"])
        assert "clip-003" in errors
        assert "clip-004" in errors
        assert "secret.wav" not in errors
        assert "hidden.wav" not in errors
        assert "broken.wav" not in errors

        # Both failed references are excluded from the denominators.
        assert run["reference_words"] == 4
        assert run["normalized_reference_words"] == 4
        assert round(run["wer"], 6) == 0.75
        assert run["wer_normalized"] == 0
        assert run["cer_normalized"] == 0
        assert run["cer"] > 0

        scored = {clip["id"]: clip for clip in run["clips"]}
        assert scored["clip-001"]["scored"] is True
        assert scored["clip-001"]["wer"] == 1
        assert scored["clip-001"]["wer_normalized"] == 0
        assert scored["clip-002"]["wer"] == 0.5
        assert scored["clip-002"]["wer_normalized"] == 0
        assert scored["clip-003"]["scored"] is False
        assert scored["clip-003"]["wer"] is None
        assert scored["clip-004"]["scored"] is False
        assert scored["clip-004"]["cer_normalized"] is None


def test_report_uses_clip_ids_and_reports_excluded_count(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    report = benchmark.build_report(runs, clips, "python scripts/benchmark.py")

    for clip in clips:
        assert clip["id"] in report
    for filename in ["secret.wav", "hidden.wav", "clip-001.wav", "clip-002.wav", "clip-003.wav", "clip-004.wav"]:
        assert filename not in report
    assert "Excluded clip count: `ur` 2, `auto` 2." in report
    assert "WER (normalized)" in report
    assert "CER (normalized)" in report
    assert "Transcription failed for clip-003" in report
    assert "Prepare failed for clip-004" in report
