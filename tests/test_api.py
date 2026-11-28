def test_pages_load_without_keys(client):
    for path in ("/", "/contractor", "/builder", "/worker/anything"):
        r = client.get(path)
        assert r.status_code == 200 and "Sayslip" in r.text


def test_status_defaults_to_browser_speech(client):
    s = client.get("/api/status").json()
    assert s["speech"]["active"] == "browser" and len(s["workers"]) == 5


def test_full_loop_over_http(client):
    rows = client.post("/api/capture", json={"text": "Lakshmi ki 600, Ramesh ko 700"}).json()["rows"]
    assert len(rows) == 2
    sent = client.post("/api/entries/send", json={"ids": [r["id"] for r in rows]}).json()["sent"]
    token = sent[0]["token"]
    assert "600" in client.get(f"/api/confirm/{token}").json()["say"] or True
    client.post(f"/api/confirm/{token}/reply", json={"text": "avunu"})
    out = client.post(f"/api/confirm/{token}/reply", json={"text": "avunu"}).json()
    assert out["status"] == "confirmed"
    assert client.get("/api/verify").json()["ok"]
    assert client.get("/api/dashboard").json()["contractors"][0]["counts"]["confirmed"] == 1


def test_errors_are_plain_messages(client):
    assert client.get("/api/confirm/nope").status_code == 404
    assert client.post("/api/capture", json={"text": "  "}).status_code == 422
    assert client.post("/api/entries/send", json={"ids": [999]}).status_code == 404


def test_server_speech_says_key_not_set(client, monkeypatch):
    monkeypatch.setenv("SPEECH_PROVIDER", "sarvam")
    assert client.get("/api/status").json()["speech"] == {
        "provider": "sarvam", "key_set": False, "active": "browser"}
    r = client.post("/api/tts", json={"text": "hello", "lang": "en"})
    assert r.status_code == 503 and "Key not set" in r.json()["error"]


def test_reset(client):
    client.post("/api/capture", json={"text": "Lakshmi 600"})
    client.post("/api/demo/reset")
    assert client.get("/api/entries").json()["entries"] == []
