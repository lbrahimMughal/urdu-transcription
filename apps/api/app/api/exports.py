import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_job, get_session
from app.services.export_service import ExportFormat, generate_export

router = APIRouter(tags=["exports"])
logger = logging.getLogger("app.exports")


@router.get("/jobs/{job_id}/export/{format}")
def export_transcript(job_id: UUID, format: ExportFormat, session: Session = Depends(get_session)):
    job = get_job(session, job_id)
    if job.status != "completed":
        raise HTTPException(409, "Exports are available after transcription completes.")
    content = generate_export(job, job.segments, format)
    logger.info("export_generated", extra={"job_id": str(job_id)})
    media_types = {"txt": "text/plain; charset=utf-8", "srt": "application/x-subrip; charset=utf-8", "json": "application/json"}
    # UUID-based download names avoid filename/header injection; original name stays in metadata.
    return Response(content, media_type=media_types[format], headers={"Content-Disposition": f'attachment; filename="transcript-{job.id}.{format}"'})
