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


class SelectiveCrashEngine:
    """Test double that crashes only for one language."""

    def __init__(self, settings):
        self.settings = settings
        self.device = "cpu"
        self.compute_type = "int8"
        self.calls = []

    def load(self):
        pass

    def transcribe(self, path):
        self.calls.append(path.name)
        if path.name == "clip-003.wav" and self.settings.whisper_language == "auto":
            raise ProcessingError("Transcription failed for hidden.wav")
        text = {
            "clip-001.wav": "one two",
            "clip-002.wav": "three four",
            "clip-003.wav": "six seven eight nine",
        }.get(path.name, "")
        return TranscriptionResult(self.settings.whisper_language, [TranscriptSegment(0, 1, text)], {})


def make_clip(clip_id, reference, error=None, filename=None, speech=True, duration=2.0):
    name = filename or f"{clip_id}.wav"
    return {
        "id": clip_id,
        "filenames": sorted({name, f"{clip_id}.wav", f"{clip_id}.txt"}),
        "reference": reference,
        "audio_path": Path("/tmp") / f"{clip_id}.wav",
        "duration": duration,
        "speech": speech,
        "speech_seconds": duration if speech else 0.0,
        "prepare_error": error,
    }


def make_runs(monkeypatch):
    clips = [
        make_clip("clip-001", "Hello, world!"),
        make_clip("clip-002", "اردو زبان۔"),
        make_clip("clip-003", "ignored reference", filename="secret.wav"),
        make_clip("clip-004", "many extra reference words here", error="Prepare failed for hidden.wav", filename="hidden.wav"),
        make_clip("clip-005", "silent words", speech=False, duration=10.0),
    ]
    monkeypatch.setattr(benchmark, "FasterWhisperEngine", FakeEngine)
    FakeEngine.instances = []
    runs = {
        language: benchmark.run_language(language, "small", clips)
        for language in benchmark.LANGUAGES
    }
    benchmark.align_runs(runs)
    return clips, runs


def test_normalize_scoring_text_removes_punctuation_and_handles_decimals_and_hyphens():
    assert benchmark.normalize_scoring_text("آج Python، Machine Learning؟") == "آج python machine learning"
    assert benchmark.normalize_scoring_text("Hello, world! ۔") == "hello world"
    assert benchmark.normalize_scoring_text("اردو، زبان؛ سوال؟") == "اردو زبان سوال"
    assert benchmark.normalize_scoring_text("Price 3.14 - اردو، زبان!") == "price 3.14 اردو زبان"
    assert benchmark.normalize_scoring_text("2024-2025") == "2024 2025"
    assert benchmark.normalize_scoring_text("v1.2.3") == "v1.2.3"
    assert benchmark.normalize_scoring_text("مقدار 3.5 ہے۔") == "مقدار 3.5 ہے"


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


def test_speech_miss_is_scored_with_empty_hypothesis_and_reported_separately(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    for language in benchmark.LANGUAGES:
        run = runs[language]
        assert run["speech_miss_count"] == 1
        assert run["speech_misses"] == ["clip-005"]
        miss = {clip["id"]: clip for clip in run["clips"]}["clip-005"]
        assert miss["scored"] is True
        assert miss["speech_miss"] is True
        assert miss["transcribed"] is False
        assert miss["error"] is None
        assert miss["wer"] == 1
        assert miss["cer"] == 1
        assert miss["wer_normalized"] == 1
        assert miss["cer_normalized"] == 1
        # The speech-miss reference is included in the overall denominators.
        assert run["reference_words"] == 6
        assert round(run["wer"], 6) == round(5 / 6, 6)
        assert round(run["wer_normalized"], 6) == round(1 / 3, 6)


def test_only_unreadable_or_crashed_clips_are_excluded(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    for language in benchmark.LANGUAGES:
        run = runs[language]
        assert run["scored_clip_count"] == 3
        assert run["excluded_clip_count"] == 2
        assert [entry["id"] for entry in run["excluded_clips"]] == ["clip-003", "clip-004"]
        reasons = " ".join(entry["reason"] for entry in run["excluded_clips"])
        assert "clip-003" in reasons
        assert "clip-004" in reasons
        assert "secret.wav" not in reasons
        assert "hidden.wav" not in reasons
        scored = {clip["id"]: clip for clip in run["clips"]}
        assert scored["clip-003"]["scored"] is False
        assert scored["clip-003"]["wer"] is None
        assert scored["clip-004"]["scored"] is False
        assert scored["clip-004"]["cer_normalized"] is None


def test_align_runs_scores_both_languages_on_the_same_clip_set(monkeypatch):
    clips = [
        make_clip("clip-001", "one two"),
        make_clip("clip-002", "three four five"),
        make_clip("clip-003", "six seven eight nine", filename="hidden.wav"),
    ]
    monkeypatch.setattr(benchmark, "FasterWhisperEngine", SelectiveCrashEngine)
    runs = {
        language: benchmark.run_language(language, "small", clips)
        for language in benchmark.LANGUAGES
    }
    # Before alignment, `ur` includes clip-003 while `auto` crashed on it.
    assert runs["ur"]["reference_words"] == 9
    assert runs["auto"]["reference_words"] == 5

    benchmark.align_runs(runs)

    assert runs["ur"]["reference_words"] == 5
    assert runs["auto"]["reference_words"] == 5
    assert runs["ur"]["evaluated_clip_count"] == 2
    assert runs["auto"]["evaluated_clip_count"] == 2
    assert runs["ur"]["excluded_ids"] == ["clip-003"]
    assert runs["auto"]["excluded_ids"] == ["clip-003"]
    assert runs["ur"]["excluded_clips"] == runs["auto"]["excluded_clips"]
    assert "auto" in runs["ur"]["excluded_clips"][0]["reason"]
    assert "hidden.wav" not in runs["ur"]["excluded_clips"][0]["reason"]
    assert round(runs["ur"]["wer"], 6) == 0.2
    assert runs["ur"]["wer"] == runs["auto"]["wer"]


def test_rtf_uses_only_clips_that_were_actually_transcribed(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    for language in benchmark.LANGUAGES:
        run = runs[language]
        # Only clip-001 and clip-002 were transcribed: 2 s each.
        assert run["transcribed_clip_count"] == 2
        assert run["transcribed_duration"] == 4.0
        assert run["total_duration"] == 18.0
        assert run["rtf"] == run["transcription_seconds"] / 4.0
        scored = {clip["id"]: clip for clip in run["clips"]}
        assert scored["clip-001"]["transcribed"] is True
        assert scored["clip-002"]["transcribed"] is True
        assert scored["clip-003"]["transcribed"] is False
        assert scored["clip-005"]["transcribed"] is False
        assert scored["clip-005"]["rtf"] is None


def test_report_uses_clip_ids_and_reports_misses_and_exclusions(monkeypatch):
    clips, runs = make_runs(monkeypatch)

    report = benchmark.build_report(runs, clips, "python scripts/benchmark.py")

    for clip in clips:
        assert clip["id"] in report
    for filename in ["secret.wav", "hidden.wav", "clip-001.wav", "clip-002.wav", "clip-003.wav", "clip-004.wav", "clip-005.wav"]:
        assert filename not in report
    assert "Excluded clip count: 2." in report
    assert "No-speech miss count: 1." in report
    assert "## No-speech misses" in report
    assert "| clip-005 |" in report
    assert "WER (normalized)" in report
    assert "CER (normalized)" in report
    assert "Transcription failed for clip-003" in report
    assert "Prepare failed for clip-004" in report
