"""Exercise the real local API; no ASR mocks or hard-coded transcript output."""
import argparse
import json
import time
import wave
from pathlib import Path

import httpx

parser = argparse.ArgumentParser()
parser.add_argument("--audio", type=Path, help="Permission-cleared Urdu recording (optional)")
parser.add_argument("--api", default="http://127.0.0.1:8001/api")
arguments = parser.parse_args()
root = Path(__file__).resolve().parents[1]
silence = root / "data/test-silence.wav"
silence.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(silence), "wb") as output:
    output.setnchannels(1)
    output.setsampwidth(2)
    output.setframerate(16000)
    output.writeframes(bytes(16000 * 2 * 5))


def wait(client: httpx.Client, job_id: str) -> dict:
    deadline = time.monotonic() + 1800
    while time.monotonic() < deadline:
        response = client.get(f"/jobs/{job_id}")
        response.raise_for_status()
        job = response.json()
        if job["status"] not in {"uploaded", "queued", "processing"} and job["runtime_seconds"] is not None:
            return job
        time.sleep(1)
    raise RuntimeError("Transcription exceeded the 30-minute verification timeout.")


with httpx.Client(base_url=arguments.api + "/", timeout=60) as client:
    health = client.get("health").json()
    assert health["status"] == "ok", health
    for source, expected in [(silence, "silent")] + ([(arguments.audio, "completed")] if arguments.audio else []):
        with source.open("rb") as audio:
            response = client.post("jobs", files={"file": (source.name, audio, "application/octet-stream")})
        assert response.status_code == 202, response.text
        job = wait(client, response.json()["id"])
        assert job["status"] == expected, job.get("error_message")
        segments = client.get(f"jobs/{job['id']}/segments").json()
        if expected == "silent":
            assert segments == []
            client.delete(f"jobs/{job['id']}").raise_for_status()
        else:
            assert segments
            previous_end = 0
            for segment in segments:
                assert previous_end <= segment["start_seconds"] < segment["end_seconds"] <= job["duration_seconds"]
                assert segment["corrected_text"] == segment["original_text"]
                previous_end = segment["end_seconds"]
            media = client.get(f"jobs/{job['id']}/media", headers={"Range": "bytes=0-99"})
            assert media.status_code == 206
            original = segments[0]["original_text"]
            edit_url = f"jobs/{job['id']}/segments/{segments[0]['id']}"
            corrected = original.strip() + " Python"
            client.patch(edit_url, json={"corrected_text": corrected}).raise_for_status()
            saved = client.get(f"jobs/{job['id']}/segments").json()[0]
            assert saved["original_text"] == original
            assert saved["corrected_text"] == corrected
            for extension in ("txt", "srt", "json"):
                export = client.get(f"jobs/{job['id']}/export/{extension}")
                export.raise_for_status()
                assert corrected in export.content.decode("utf-8")
                if extension == "json":
                    assert export.json()["segments"][0]["original_text"] == original
            client.patch(edit_url, json={"corrected_text": original}).raise_for_status()
        print(json.dumps({"filename": source.name, "job_id": job["id"], "status": job["status"], "segments": len(segments),
                          "duration_seconds": job["duration_seconds"], "runtime_seconds": job["runtime_seconds"], "device": job["device"], "compute_type": job["compute_type"]}))
