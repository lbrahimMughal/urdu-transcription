import json
import logging
import math
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.core.errors import ProcessingError

logger = logging.getLogger("app.audio")
SAMPLE_RATE = 16000


@dataclass(frozen=True)
class MediaInfo:
    duration_seconds: float
    format_name: str


class AudioService:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _run(self, arguments: list[str], timeout: int) -> str:
        try:
            completed = subprocess.run(arguments, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, shell=False)
        except FileNotFoundError as error:
            raise ProcessingError("FFmpeg or ffprobe is missing. Install FFmpeg or configure its executable paths in .env.") from error
        except subprocess.TimeoutExpired as error:
            raise ProcessingError("Audio preparation timed out. Try a shorter recording.") from error
        if completed.returncode != 0:
            logger.error("media_command_failed: %s", completed.stderr[-1500:])
            raise ProcessingError("The recording could not be decoded. It may be corrupted, unsupported, or contain no usable audio.")
        return completed.stdout

    def probe_media(self, source: Path) -> MediaInfo:
        output = self._run([self.settings.ffprobe_binary, "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries", "format=duration,format_name:stream=codec_type,duration", "-of", "json", str(source)], timeout=30)
        try:
            payload = json.loads(output)
            streams = payload.get("streams", [])
            if not any(stream.get("codec_type") == "audio" for stream in streams):
                raise ProcessingError("This recording does not contain an audio track.")
            raw_duration = payload.get("format", {}).get("duration")
            if raw_duration is None:
                raw_duration = max(float(stream.get("duration", 0)) for stream in streams)
            duration = float(raw_duration)
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError("Invalid duration")
        except (ValueError, TypeError, KeyError) as error:
            raise ProcessingError("The recording duration could not be determined. Convert it to WAV or MP4 and try again.") from error
        if duration > self.settings.max_duration_minutes * 60:
            raise ProcessingError(f"Recording exceeds the {self.settings.max_duration_minutes}-minute duration limit.")
        return MediaInfo(duration, payload.get("format", {}).get("format_name", "unknown"))

    def extract_audio(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        # A decoding cap also limits forged container durations and decompression expansion.
        self._run([self.settings.ffmpeg_binary, "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe", "-i", str(source), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", "-t", str(self.settings.max_duration_minutes * 60 + 1), str(target)], timeout=max(120, self.settings.max_duration_minutes * 30))
        duration = self.get_duration(target)
        if duration > self.settings.max_duration_minutes * 60:
            raise ProcessingError(f"Decoded audio exceeds the {self.settings.max_duration_minutes}-minute duration limit.")
        if duration <= 0:
            raise ProcessingError("The decoded audio track is empty.")

    def normalize_audio(self, source: Path, target: Path) -> None:
        """Convert channels, sample rate, and encoding without rewriting source media."""
        self.extract_audio(source, target)

    @staticmethod
    def get_duration(audio_path: Path) -> float:
        with wave.open(str(audio_path), "rb") as audio:
            return audio.getnframes() / audio.getframerate()

    def detect_speech(self, audio_path: Path) -> tuple[bool, float]:
        try:
            from faster_whisper.audio import decode_audio
            from faster_whisper.vad import VadOptions, get_speech_timestamps
            audio = decode_audio(str(audio_path), sampling_rate=SAMPLE_RATE)
            chunks = get_speech_timestamps(audio, VadOptions(threshold=self.settings.vad_threshold, min_speech_duration_ms=self.settings.vad_min_speech_ms, min_silence_duration_ms=500, speech_pad_ms=200))
            speech_seconds = sum(chunk["end"] - chunk["start"] for chunk in chunks) / SAMPLE_RATE
            return bool(chunks), speech_seconds
        except Exception as error:
            raise ProcessingError("Speech detection failed. Check the Faster-Whisper/ONNX Runtime installation and the API log.") from error
