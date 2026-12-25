import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_job, get_session
from app.db.models import Job, Segment
from app.schemas.jobs import JobResponse, SegmentEdit, SegmentResponse
from app.services.storage import contained_path, store_upload, validate_upload

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger("app.jobs")
ACTIVE_STATUSES = ("uploaded", "queued", "processing")


@router.post("", response_model=JobResponse, status_code=202)
async def upload_job(request: Request, file: UploadFile = File(...), session: Session = Depends(get_session)):
    settings = request.app.state.settings
    filename, extension = validate_upload(file)
    active = session.scalar(select(func.count()).select_from(Job).where(Job.status.in_(ACTIVE_STATUSES)))
    if active >= settings.max_pending_jobs:
        raise HTTPException(429, "Processing queue is full. Wait for a recording to finish.")
    job_id = str(uuid4())
    source = f"uploads/{job_id}{extension}"
    target = contained_path(settings.data_dir, source)
    await store_upload(file, target, settings.max_upload_mb * 1024 * 1024)
    job = Job(id=job_id, original_filename=filename, stored_filename=target.name,
              media_type=file.content_type or "application/octet-stream", source_path=source,
              model_name=settings.whisper_model, language_configuration=settings.whisper_language,
              device=settings.whisper_device, compute_type=settings.whisper_compute_type,
              vad_enabled=settings.enable_vad, status="queued", stage="queued",
              runtime_metadata={"beam_size": settings.whisper_beam_size, "cpu_threads": settings.whisper_cpu_threads,
                                "vad_threshold": settings.vad_threshold, "vad_min_speech_ms": settings.vad_min_speech_ms})
    try:
        session.add(job)
        session.commit()
        request.app.state.worker.submit(job_id)
    except Exception:
        session.rollback()
        target.unlink(missing_ok=True)
        if session.get(Job, job_id):
            session.delete(job)
            session.commit()
        raise
    logger.info("job_created", extra={"job_id": job_id})
    return job


@router.get("", response_model=list[JobResponse])
def list_jobs(offset: int = 0, limit: int = 100, session: Session = Depends(get_session)):
    if offset < 0 or limit < 1 or limit > 200:
        raise HTTPException(422, "Invalid pagination. Limit must be between 1 and 200.")
    return session.scalars(select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit)).all()


@router.get("/{job_id}", response_model=JobResponse)
def job_detail(job_id: UUID, session: Session = Depends(get_session)):
    return get_job(session, job_id)


@router.get("/{job_id}/segments", response_model=list[SegmentResponse])
def job_segments(job_id: UUID, session: Session = Depends(get_session)):
    get_job(session, job_id)
    return session.scalars(select(Segment).where(Segment.job_id == str(job_id)).order_by(Segment.segment_index)).all()


@router.patch("/{job_id}/segments/{segment_id}", response_model=SegmentResponse)
def edit_segment(job_id: UUID, segment_id: int, edit: SegmentEdit, session: Session = Depends(get_session)):
    job = get_job(session, job_id)
    if job.status != "completed":
        raise HTTPException(409, "Only completed transcripts can be edited.")
    segment = session.get(Segment, segment_id)
    if segment is None or segment.job_id != str(job_id):
        raise HTTPException(404, "Transcript segment not found.")
    segment.corrected_text = edit.corrected_text
    session.commit()
    session.refresh(segment)
    return segment


@router.get("/{job_id}/media")
def job_media(job_id: UUID, request: Request, session: Session = Depends(get_session)):
    job = get_job(session, job_id)
    if not job.audio_path:
        raise HTTPException(409, "Playback audio is not ready.")
    path = contained_path(request.app.state.settings.data_dir, job.audio_path)
    if not path.is_file():
        raise HTTPException(404, "Playback audio is missing from local storage.")
    return FileResponse(path, media_type="audio/wav")


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: UUID, request: Request, session: Session = Depends(get_session)):
    job = get_job(session, job_id)
    if job.status in ACTIVE_STATUSES:
        raise HTTPException(409, "Wait for processing to finish before deleting this recording.")
    data_dir = request.app.state.settings.data_dir
    paths = [contained_path(data_dir, job.source_path)]
    if job.audio_path:
        paths.append(contained_path(data_dir, job.audio_path))
    else:
        paths.append(contained_path(data_dir, f"processed/{job.id}.wav"))
    paths.extend(contained_path(data_dir, f"exports/{job.id}.{extension}") for extension in ("txt", "srt", "json"))
    for path in paths:
        path.unlink(missing_ok=True)
    session.delete(job)
    session.commit()
    return Response(status_code=204)
