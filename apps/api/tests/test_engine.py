from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from app.core.config import Settings
from app.core.errors import ProcessingError
from app.transcription.faster_whisper_engine import FasterWhisperEngine


def test_auto_cuda_failure_retries_cpu(monkeypatch):
    engine = FasterWhisperEngine(Settings())
    engine.device = "cuda"
    engine.compute_type = "float16"
    failing_model = Mock()
    failing_model.transcribe.side_effect = RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
    engine.model = failing_model
    working_model = Mock()
    working_model.transcribe.return_value = ([SimpleNamespace(start=0, end=1, text="اردو Python")], SimpleNamespace(language="ur", language_probability=1.0))

    def load():
        if engine.model is None:
            assert engine.device == "cpu"
            engine.model = working_model

    monkeypatch.setattr(engine, "load", load)
    result = engine.transcribe(Path("test.wav"))
    assert result.segments[0].text == "اردو Python"
    assert result.metadata["device"] == "cpu"
    assert result.metadata["compute_type"] == "int8"
    assert result.metadata["cpu_fallback"] is True
    working_model.transcribe.assert_called_once()


def test_explicit_cuda_does_not_change_configuration():
    engine = FasterWhisperEngine(Settings(whisper_device="cuda"))
    engine.model = Mock()
    engine.model.transcribe.side_effect = RuntimeError("CUDA unavailable")
    with pytest.raises(ProcessingError, match="recognition failed"):
        engine.transcribe(Path("test.wav"))
    assert engine.device == "cuda"


def test_model_cache_loaded_once(monkeypatch, tmp_path):
    import faster_whisper
    constructor = Mock(return_value=Mock())
    monkeypatch.setattr(faster_whisper, "WhisperModel", constructor)
    engine = FasterWhisperEngine(Settings(data_dir=tmp_path, whisper_device="cpu"))
    engine.load()
    engine.load()
    constructor.assert_called_once()
