import asyncio
import httpx

from app.db.models import Job, Segment
from app.services.export_service import generate_export
from app.services.transcription_service import order_segments
from app.transcription.base import TranscriptSegment


def test_request_body_limit(client):
    response = client.post("/api/jobs", files={"file": ("large.wav", bytes(2 * 1024 * 1024), "audio/wav")}, headers={"Origin": "http://127.0.0.1:3000"})
    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"


def test_chunked_request_body_limit(client, application):
    async def content():
        yield b'--testboundary\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'
        for _ in range(3):
            yield bytes(512 * 1024)
        yield b'\r\n--testboundary--\r\n'

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url="http://local") as asynchronous:
            response = await asynchronous.post("/api/jobs", content=content(), headers={"Content-Type": "multipart/form-data; boundary=testboundary"})
            assert response.status_code == 413
    asyncio.run(run())


def test_queue_limit(client, application):
    application.state.settings.max_pending_jobs = 1
    assert client.post("/api/jobs", files={"file": ("one.wav", b"data", "audio/wav")}).status_code == 202
    assert client.post("/api/jobs", files={"file": ("two.wav", b"data", "audio/wav")}).status_code == 429


def test_bad_pagination(client):
    assert client.get("/api/jobs?limit=201").status_code == 422
    assert client.get("/api/jobs?offset=-1").status_code == 422


def test_export_order_utf8_newlines():
    class Metadata:
        original_filename = "اردو.wav"
    first = Segment(segment_index=1, start_seconds=0, end_seconds=1.5, original_text="اصل", corrected_text="اردو\rPython\n\nبات")
    second = Segment(segment_index=2, start_seconds=2, end_seconds=4, original_text="دو", corrected_text="second")
    result = generate_export(Metadata(), [second, first], "srt").decode("utf-8")
    assert result.startswith("1\n00:00:00,000 --> 00:00:01,500\nاردو\nPython\nبات\n\n2\n")


def test_nonfinite_and_empty_asr_segments():
    assert order_segments([TranscriptSegment(float("nan"), 2, "text"), TranscriptSegment(0, 1, "   ")], 10) == []


def test_missing_media(client, application):
    response = client.post("/api/jobs", files={"file": ("audio.wav", b"data", "audio/wav")})
    job_id = response.json()["id"]
    assert client.get(f"/api/jobs/{job_id}/media").status_code == 409
    with application.state.sessions() as session:
        job = session.get(Job, job_id)
        job.audio_path = f"processed/{job_id}.wav"
        session.commit()
    assert client.get(f"/api/jobs/{job_id}/media").status_code == 404


def test_failed_partial_audio_cleanup(client, application):
    response = client.post("/api/jobs", files={"file": ("audio.wav", b"data", "audio/wav")})
    job_id = response.json()["id"]
    with application.state.sessions() as session:
        job = session.get(Job, job_id)
        job.status = "failed"
        session.commit()
    partial = application.state.settings.data_dir / f"processed/{job_id}.wav"
    partial.parent.mkdir()
    partial.write_bytes(b"partial")
    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert not partial.exists()
