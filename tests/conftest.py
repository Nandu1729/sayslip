import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DATABASE_PATH"] = ":memory:"
for key in ("SARVAM_API_KEY", "SPEECH_PROVIDER"):
    os.environ.pop(key, None)

from app import db, local_speech  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    db.close()
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "0")
    monkeypatch.setattr(db, "now", db.now)
    monkeypatch.setattr(local_speech, "can_transcribe", lambda: False)
    db.seed_demo_workers(db.conn())
    yield
    db.close()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)
