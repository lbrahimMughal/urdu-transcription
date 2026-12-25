import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def application(tmp_path, monkeypatch):
    from app.services.job_service import JobWorker
    monkeypatch.setattr(JobWorker, "submit", lambda self, job_id: None)
    return create_app(Settings(data_dir=tmp_path, max_upload_mb=1, database_url=""))


@pytest.fixture
def client(application):
    with TestClient(application) as client:
        yield client
