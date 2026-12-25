"""Real FFmpeg integration tests. Skip only when binaries are unavailable."""
import shutil
import subprocess
import wave
import pytest
from app.core.config import Settings
from app.core.errors import ProcessingError
from app.services.audio_service import AudioService


@pytest.fixture
def audio_service(tmp_path):
    settings = Settings(data_dir=tmp_path)
    if not shutil.which(settings.ffmpeg_binary) or not shutil.which(settings.ffprobe_binary):
        pytest.skip("FFmpeg and ffprobe must be installed/configured for media integration tests")
    return AudioService(settings)


@pytest.mark.parametrize("extension", ["wav", "mp3", "mp4"])
def test_real_media_extraction(audio_service, tmp_path, extension):
    original = tmp_path / "source.wav"
    with wave.open(str(original), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(44100)
        output.writeframes(bytes(44100 * 4))
    source = original
    if extension != "wav":
        source = tmp_path / f"source.{extension}"
        command = [audio_service.settings.ffmpeg_binary, "-nostdin", "-v", "error", "-i", str(original)]
        if extension == "mp4":
            command += ["-f", "lavfi", "-i", "color=c=black:s=160x120:r=10:d=1", "-c:v", "mpeg4", "-c:a", "aac", "-shortest"]
        command += [str(source)]
        subprocess.run(command, check=True, capture_output=True, timeout=30)
    assert audio_service.probe_media(source).duration_seconds > 0
    target = tmp_path / "normalized.wav"
    audio_service.normalize_audio(source, target)
    with wave.open(str(target), "rb") as normalized:
        assert normalized.getframerate() == 16000
        assert normalized.getnchannels() == 1
        assert normalized.getsampwidth() == 2
    assert audio_service.detect_speech(target)[0] is False


def test_real_corrupted_recording(audio_service, tmp_path):
    source = tmp_path / "corrupted.mp3"
    source.write_bytes(b"This is not an MP3")
    with pytest.raises(ProcessingError, match="decoded"):
        audio_service.probe_media(source)
