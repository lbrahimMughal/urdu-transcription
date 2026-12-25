from uuid import uuid4
import pytest

from app.db.models import Job, Segment


@pytest.fixture
def completed_job(application, client):
    with application.state.sessions() as session:
        job = Job(id=str(uuid4()), original_filename="اردو.mp3", stored_filename="audio.mp3", media_type="audio/mpeg", status="completed", stage="completed",
                  model_name="small", language_configuration="ur", device="cpu", compute_type="int8", vad_enabled=True, source_path="uploads/audio.mp3", duration_seconds=12, runtime_seconds=6)
        session.add(job)
        session.flush()
        session.add(Segment(job_id=job.id, segment_index=1, start_seconds=4, end_seconds=9.25, original_text="آج ہم machine learning سیکھیں گے", corrected_text="آج ہم machine learning سیکھیں گے"))
        session.commit()
        return job.id


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["configuration"]["model"] == "small"


@pytest.mark.parametrize("name,mime", [("file.exe", "application/octet-stream"), ("file.mp3", "text/plain"), ("file.txt", "audio/wav")])
def test_unsupported_upload(client, name, mime):
    assert client.post("/api/jobs", files={"file": (name, b"bad", mime)}).status_code == 415


def test_oversize_upload(client, application):
    assert client.post("/api/jobs", files={"file": ("huge.mp3", b"x" * (1024 * 1024 + 1), "audio/mpeg")}).status_code == 413
    assert list((application.state.settings.data_dir / "uploads").iterdir()) == []


def test_empty_upload(client):
    assert client.post("/api/jobs", files={"file": ("empty.wav", b"", "audio/wav")}).status_code == 422


def test_upload_stores_safely(client, application):
    response = client.post("/api/jobs", files={"file": ("../../record.wav", b"test", "audio/wav")})
    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "queued"
    assert payload["original_filename"] == "record.wav"
    assert "source_path" not in payload
    assert len(list((application.state.settings.data_dir / "uploads").iterdir())) == 1


def test_patch_preserves_original(client, completed_job):
    segment = client.get(f"/api/jobs/{completed_job}/segments").json()[0]
    endpoint = f"/api/jobs/{completed_job}/segments/{segment['id']}"
    changed = "آج ہم Python سیکھیں گے"
    assert client.patch(endpoint, json={"corrected_text": changed}).status_code == 200
    saved = client.get(f"/api/jobs/{completed_job}/segments").json()[0]
    assert saved["corrected_text"] == changed
    assert saved["original_text"] == segment["original_text"]
    assert client.patch(endpoint, json={"corrected_text": "x", "original_text": "overwritten"}).status_code == 422


def test_segment_cannot_cross_jobs(client, completed_job):
    other = client.post("/api/jobs", files={"file": ("other.wav", b"test", "audio/wav")}).json()["id"]
    assert client.patch(f"/api/jobs/{completed_job}/segments/999999", json={"corrected_text": "x"}).status_code == 404
    assert client.patch(f"/api/jobs/{other}/segments/1", json={"corrected_text": "x"}).status_code == 409


@pytest.mark.parametrize("format", ["txt", "srt", "json"])
def test_exports(client, completed_job, format):
    segment = client.get(f"/api/jobs/{completed_job}/segments").json()[0]
    client.patch(f"/api/jobs/{completed_job}/segments/{segment['id']}", json={"corrected_text": "اردو اور Python"})
    response = client.get(f"/api/jobs/{completed_job}/export/{format}")
    assert response.status_code == 200
    assert "اردو اور Python" in response.content.decode("utf-8")
    if format == "srt":
        assert "00:00:04,000 --> 00:00:09,250" in response.text
    if format == "json":
        assert response.json()["segments"][0]["original_text"] == segment["original_text"]
        assert response.json()["job"]["model_name"] == "small"


def test_evaluation(client, completed_job):
    response = client.post("/api/evaluation", json={"reference": "ہم اردو بولتے ہیں", "hypothesis": "ہم اردو لکھتے ہیں", "job_id": completed_job})
    assert response.status_code == 200
    assert response.json()["wer"] == .25
    assert response.json()["rtf"] == .5


def test_missing_job_and_invalid_id(client):
    assert client.get(f"/api/jobs/{uuid4()}").status_code == 404
    assert client.get("/api/jobs/not-an-id").status_code == 422


def test_delete_cleanup(client, completed_job, application):
    path = application.state.settings.data_dir / "uploads/audio.mp3"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"original")
    assert client.delete(f"/api/jobs/{completed_job}").status_code == 204
    assert not path.exists()
    assert client.get(f"/api/jobs/{completed_job}/segments").status_code == 404


def test_queued_delete_and_export_rejected(client):
    job = client.post("/api/jobs", files={"file": ("audio.wav", b"data", "audio/wav")}).json()["id"]
    assert client.delete(f"/api/jobs/{job}").status_code == 409
    assert client.get(f"/api/jobs/{job}/export/srt").status_code == 409


def test_untrusted_origin_rejected(client):
    assert client.post("/api/jobs", headers={"Origin": "https://other.example"}, files={"file": ("audio.wav", b"test", "audio/wav")}).status_code == 403
