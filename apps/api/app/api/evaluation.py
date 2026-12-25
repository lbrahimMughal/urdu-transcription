from uuid import UUID
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.api.dependencies import get_job, get_session
from app.services.evaluation_service import calculate_cer, calculate_rtf, calculate_wer

router = APIRouter(tags=["evaluation"])


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference: str = Field(max_length=200000)
    hypothesis: str = Field(max_length=200000)
    job_id: UUID | None = None


@router.post("/evaluation")
def evaluate(body: EvaluationRequest, session: Session = Depends(get_session)):
    job = get_job(session, body.job_id) if body.job_id else None
    return {"wer": calculate_wer(body.reference, body.hypothesis), "cer": calculate_cer(body.reference, body.hypothesis),
            "duration_seconds": job.duration_seconds if job else None, "runtime_seconds": job.runtime_seconds if job else None,
            "rtf": calculate_rtf(job.runtime_seconds, job.duration_seconds) if job else None,
            "normalization": "Whitespace collapsed and trimmed. Case, punctuation, Urdu letters, Latin script, and Unicode codepoints retained; CER includes normalized spaces. Empty reference: jiwer counts insertions."}
