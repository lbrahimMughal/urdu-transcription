import wave
from uuid import uuid4
from unittest.mock import Mock
import pytest

from app.core.config import Settings
from app.core.errors import ProcessingError
from app.db.models import Job
from app.services.audio_service import AudioService, MediaInfo
from app.services.job_service import JobWorker
from app.transcription.base import TranscriptSegment, TranscriptionResult


def create_job(application):
    with application.state.sessions() as session:
        job = Job(id=str(uuid4()), original_filename="test.wav", stored_filename="test.wav", media_type="audio/wav", status="queued", stage="queued", model_name="small", language_configuration="ur", device="auto", compute_type="auto", vad_enabled=True, source_path="uploads/test.wav")
        session.add(job)
        session.commit()
        return job.id


def worker(application):
    result = JobWorker(application.state.settings, application.state.sessions)
    result.audio = Mock()
    result.audio.probe_media.return_value = MediaInfo(10, "wav")
    result.audio.get_duration.return_value = 10
    result.engine = Mock(device="cpu", compute_type="int8")
    return result


def test_worker_silence_skips_asr(application, client):
    job = create_job(application)
    instance = worker(application)
    instance.audio.detect_speech.return_value = (False, 0)
    instance.process(job)
    data = client.get(f"/api/jobs/{job}").json()
    assert data["status"] == "silent"
    assert data["runtime_seconds"] is not None
    instance.engine.load.assert_not_called()
    instance.engine.transcribe.assert_not_called()
    instance.shutdown()


def test_worker_persists_segments(application, client):
    job = create_job(application)
    instance = worker(application)
    instance.audio.detect_speech.return_value = (True, 8)
    instance.engine.transcribe.return_value = TranscriptionResult("ur", [TranscriptSegment(2, 8, " اردو Python ")], {"beam_size": 5})
    instance.process(job)
    data = client.get(f"/api/jobs/{job}").json()
    assert data["status"] == "completed"
    assert data["device"] == "cpu"
    segment = client.get(f"/api/jobs/{job}/segments").json()[0]
    assert segment["original_text"] == " اردو Python "
    assert segment["corrected_text"] == segment["original_text"]
    instance.shutdown()


def test_worker_failure_is_actionable(application, client):
    job = create_job(application)
    instance = worker(application)
    instance.audio.probe_media.side_effect = ProcessingError("This recording does not contain an audio track.")
    instance.process(job)
    data = client.get(f"/api/jobs/{job}").json()
    assert data["status"] == "failed"
    assert data["error_message"] == "This recording does not contain an audio track."
    assert data["completed_at"] is not None
    instance.shutdown()


def test_restart_marks_interrupted_jobs(application, client):
    job = create_job(application)
    application.state.worker.recover_interrupted_jobs()
    assert client.get(f"/api/jobs/{job}").json()["status"] == "failed"


def test_real_silero_silence(tmp_path):
    path = tmp_path / "silent.wav"
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(bytes(16000 * 2 * 2))
    service = AudioService(Settings(data_dir=tmp_path))
    assert service.get_duration(path) == 2
    assert service.detect_speech(path) == (False, 0)


def test_missing_ffmpeg(tmp_path):
    service = AudioService(Settings(data_dir=tmp_path, ffprobe_binary="missing-ffprobe-for-test"))
    with pytest.raises(ProcessingError, match="missing"):
        service.probe_media(tmp_path / "missing.wav")


def test_duration_limit(tmp_path, monkeypatch):
    service = AudioService(Settings(data_dir=tmp_path, max_duration_minutes=1))
    monkeypatch.setattr(service, "_run", lambda *args, **kwargs: '{"format":{"duration":"61"},"streams":[{"codec_type":"audio"}]}')
    with pytest.raises(ProcessingError, match="duration limit"):
        service.probe_media(tmp_path / "test.wav")
