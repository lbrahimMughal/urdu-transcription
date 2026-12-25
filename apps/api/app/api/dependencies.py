from collections.abc import Generator
from uuid import UUID

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.db.models import Job


def get_session(request: Request) -> Generator[Session, None, None]:
    with request.app.state.sessions() as session:
        yield session


def get_job(session: Session, job_id: UUID) -> Job:
    job = session.get(Job, str(job_id))
    if job is None:
        raise HTTPException(404, "Recording not found.")
    return job
