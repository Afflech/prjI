import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # để import được `app`

from app.main import app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Mỗi test dùng một file SQLite riêng trong thư mục tạm, chạy offline với mock LLM."""
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    with TestClient(app) as test_client:  # `with` để chạy lifespan -> init_db()
        yield test_client


@pytest.fixture
def notebook(client):
    return client.post("/api/notebooks", json={"title": "Cấu trúc dữ liệu"}).json()
