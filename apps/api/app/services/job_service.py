import logging
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.errors import ProcessingError
from app.db.models import Job, Segment, utc_now
from app.services.audio_service import AudioService
from app.services.storage import contained_path
from app.services.transcription_service import order_segments
from app.transcription.faster_whisper_engine import FasterWhisperEngine

logger = logging.getLogger("app.worker")


class JobWorker:
    """One local worker limits model RAM and keeps HTTP requests responsive."""

    def __init__(self, settings: Settings, sessions: sessionmaker):
        self.settings = settings
        self.sessions = sessions
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="transcription")
        self.audio = AudioService(settings)
        self.engine = FasterWhisperEngine(settings)

    def recover_interrupted_jobs(self) -> None:
        with self.sessions() as session:
            for job in session.scalars(select(Job).where(Job.status.in_(("uploaded", "queued", "processing")))):
                job.status = "failed"
                job.stage = "failed"
                job.error_message = "Processing was interrupted by an API restart. Please upload the recording again."
                job.completed_at = utc_now()
            session.commit()

    def submit(self, job_id: str) -> None:
        self.executor.submit(self.process, job_id)

    def update(self, job_id: str, **fields) -> None:
        with self.sessions() as session:
            job = session.get(Job, job_id)
            if job is None:
                return
            for name, value in fields.items():
                setattr(job, name, value)
            session.commit()

    def process(self, job_id: str) -> None:
        started = perf_counter()
        self.update(job_id, status="processing", stage="inspecting", started_at=utc_now())
        try:
            self.run_pipeline(job_id)
        except ProcessingError as error:
            logger.exception("job_failed", extra={"job_id": job_id})
            self.update(job_id, status="failed", stage="failed", error_message=str(error))
        except Exception:
            logger.exception("job_failed", extra={"job_id": job_id})
            self.update(job_id, status="failed", stage="failed", error_message="Processing failed. Check the API log for details.")
        finally:
            self.update(job_id, runtime_seconds=round(perf_counter() - started, 3), completed_at=utc_now())

    def run_pipeline(self, job_id: str) -> None:
        with self.sessions() as session:
            job = session.get(Job, job_id)
            source = contained_path(self.settings.data_dir, job.source_path)
            configuration = dict(job.runtime_metadata)
        media = self.audio.probe_media(source)
        logger.info("media_validated", extra={"job_id": job_id})
        relative_audio = f"processed/{job_id}.wav"
        audio_path = contained_path(self.settings.data_dir, relative_audio)
        self.update(job_id, stage="preparing", duration_seconds=media.duration_seconds)
        self.audio.normalize_audio(source, audio_path)
        duration = self.audio.get_duration(audio_path)
        self.update(job_id, stage="detecting", audio_path=relative_audio, duration_seconds=duration)
        logger.info("audio_prepared", extra={"job_id": job_id})
        # Preflight Silero always runs, even if optional ASR silence filtering is disabled.
        speech, speech_seconds = self.audio.detect_speech(audio_path)
        metadata = {**configuration, "speech_seconds": speech_seconds, "silence_preflight": "silero", "media_format": media.format_name}
        if not speech:
            self.update(job_id, status="silent", stage="silent", runtime_metadata=metadata)
            return
        logger.info("speech_detected", extra={"job_id": job_id})
        self.update(job_id, stage="loading_model")
        self.engine.load()
        self.update(job_id, stage="transcribing", device=self.engine.device, compute_type=self.engine.compute_type)
        result = self.engine.transcribe(audio_path)
        segments = order_segments(result.segments, duration)
        if not segments:
            raise ProcessingError("Speech was detected, but the model returned no usable transcript. Try a clearer recording or a larger model.")
        self.update(job_id, stage="saving")
        with self.sessions() as session:
            job = session.get(Job, job_id)
            for index, segment in enumerate(segments, start=1):
                session.add(Segment(job_id=job_id, segment_index=index, start_seconds=segment.start,
                    end_seconds=segment.end, original_text=segment.text, corrected_text=segment.text))
            job.detected_language = result.language
            job.device = self.engine.device
            job.compute_type = self.engine.compute_type
            job.runtime_metadata = {**metadata, **result.metadata}
            job.status = "completed"
            job.stage = "completed"
            session.commit()
        logger.info("transcription_completed", extra={"job_id": job_id})

    def shutdown(self) -> None:
        self.executor.shutdown(wait=True)
