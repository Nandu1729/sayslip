import json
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
    monkeypatch.setattr(db, "now", db.now)
    monkeypatch.setattr(local_speech, "can_transcribe", lambda: False)
    db.conn()
    seed = Path(__file__).resolve().parent.parent / "samples" / "workers.json"
    for worker_id, name, lang, aliases in json.loads(seed.read_text(encoding="utf-8")):
        db.run("INSERT INTO workers (id,name,lang,aliases) VALUES (?,?,?,?)",
               (worker_id, name, lang, json.dumps(aliases, ensure_ascii=False)))
    yield
    db.close()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)
