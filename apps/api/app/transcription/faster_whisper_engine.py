import logging
from importlib.metadata import version
from pathlib import Path

from app.core.config import Settings
from app.core.errors import ProcessingError
from app.transcription.base import TranscriptSegment, TranscriptionResult

logger = logging.getLogger("app.asr")


class FasterWhisperEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model = None
        self.device = settings.whisper_device
        self.compute_type = settings.whisper_compute_type
        self.used_cpu_fallback = False

    def _fallback_to_cpu(self) -> bool:
        if self.settings.whisper_device != "auto" or self.settings.whisper_compute_type != "auto" or self.device != "cuda":
            return False
        logger.warning("cuda_unavailable_falling_back_to_cpu", exc_info=True)
        self.model = None
        self.device = "cpu"
        self.compute_type = "int8"
        self.used_cpu_fallback = True
        return True

    def load(self) -> None:
        if self.model is not None:
            return
        logger.info("model_loading (first use may download model weights)")
        try:
            import ctranslate2
            from faster_whisper import WhisperModel
            if self.device == "auto":
                try:
                    self.device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
                except RuntimeError:
                    self.device = "cpu"
            if self.compute_type == "auto":
                self.compute_type = "float16" if self.device == "cuda" else "int8"
            self.model = WhisperModel(self.settings.whisper_model, device=self.device, compute_type=self.compute_type,
                                      cpu_threads=self.settings.whisper_cpu_threads, num_workers=1,
                                      download_root=str(self.settings.model_cache))
        except Exception as error:
            if self._fallback_to_cpu():
                self.load()
                return
            raise ProcessingError("Whisper model initialization failed. First use needs internet to download weights. Check device settings and the API log; CPU/int8 works without CUDA.") from error

    def transcribe(self, audio_path: Path) -> TranscriptionResult:
        self.load()
        logger.info("transcription_started")
        try:
            segments, info = self.model.transcribe(str(audio_path), language=None if self.settings.whisper_language == "auto" else self.settings.whisper_language,
                task="transcribe", beam_size=self.settings.whisper_beam_size, vad_filter=self.settings.enable_vad,
                vad_parameters={"threshold": self.settings.vad_threshold, "min_speech_duration_ms": self.settings.vad_min_speech_ms, "min_silence_duration_ms": 500, "speech_pad_ms": 200},
                word_timestamps=False, condition_on_previous_text=False)
            # Consume the generator: inference is lazy and exceptions can occur here.
            result = [TranscriptSegment(segment.start, segment.end, segment.text) for segment in segments]
            metadata = {"device": self.device, "compute_type": self.compute_type, "beam_size": self.settings.whisper_beam_size,
                        "cpu_threads": self.settings.whisper_cpu_threads, "faster_whisper_version": version("faster-whisper"),
                        "ctranslate2_version": version("ctranslate2"), "language_probability": info.language_probability,
                        "language_source": "auto-detected" if self.settings.whisper_language == "auto" else "configured",
                        "vad_filter": self.settings.enable_vad, "vad_threshold": self.settings.vad_threshold,
                        "vad_min_speech_ms": self.settings.vad_min_speech_ms, "task": "transcribe", "cpu_fallback": self.used_cpu_fallback}
            return TranscriptionResult(info.language, result, metadata)
        except Exception as error:
            if self._fallback_to_cpu():
                return self.transcribe(audio_path)
            raise ProcessingError("Speech recognition failed. Check available memory, model/device settings, and the API log.") from error
