import json
import sqlite3
import wave
from array import array
from io import BytesIO

import httpx
import pytest

from app import db, local_speech, speech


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
    assert client.get(f"/api/confirm/{token}").json()["lang"] == "te"
    client.post(f"/api/confirm/{token}/reply", json={"text": "avunu"})
    out = client.post(f"/api/confirm/{token}/reply", json={"text": "avunu"}).json()
    assert out["status"] == "confirmed"
    assert client.get("/api/verify").json()["ok"]
    assert client.get("/api/dashboard").json()["contractors"][0]["counts"]["confirmed"] == 1


@pytest.mark.parametrize(("lang", "hello", "yes", "amount", "words", "recorded"), [
    ("hi", "नमस्ते", "हाँ", "पंद्रह सौ", "एक हज़ार पाँच सौ", "दर्ज हो गई"),
    ("te", "నమస్తే", "అవును", "వెయ్యి ఐదొందలు", "వెయ్యి ఐదు వందలు", "నమోదు అయ్యింది"),
    ("en", "Hello", "yes", "one thousand five hundred", "1500", "is recorded"),
])
def test_worker_call_uses_chosen_language_through_sayback(client, lang, hello, yes, amount, words, recorded):
    text = "లక్ష్మికి पंद्रह सौ advance వంద। रमेश को सात सौ।"
    capture = client.post("/api/capture", json={"text": text}).json()["rows"]
    assert [(row["wage"], row["advance"]) for row in capture] == [(1500, 100), (700, 0)]
    sent = client.post("/api/entries/send", json={"ids": [capture[0]["id"]]}).json()["sent"][0]
    path = f"/api/confirm/{sent['token']}"

    prompt = client.get(path, params={"lang": lang}).json()
    assert prompt["lang"] == lang and prompt["say"].startswith(hello)
    assert words not in prompt["say"]  # consent precedes wage disclosure in the call
    confirmed_consent = client.post(f"{path}/reply", json={"text": yes, "lang": lang}).json()
    assert confirmed_consent["stage"] == "question" and words in confirmed_consent["say"]
    assert client.get(path, params={"lang": lang}).json()["say"] == confirmed_consent["say"]
    sayback = client.post(f"{path}/reply", json={"text": yes, "lang": lang}).json()
    assert sayback["stage"] == "sayback"
    sealed = client.post(f"{path}/reply", json={"text": amount, "lang": lang}).json()
    assert sealed["status"] == "confirmed" and recorded in sealed["say"]
    assert client.get(path).json()["lang"] == "te"  # a call choice is not the worker profile


def test_corrected_call_can_choose_a_different_language(client):
    [draft] = client.post("/api/capture", json={"text": "Lakshmi five hundred"}).json()["rows"]
    def send():
        result = client.post("/api/entries/send", json={"ids": [draft["id"]]})
        return result.json()["sent"][0]["token"]

    path = f"/api/confirm/{send()}"
    client.post(f"{path}/reply", json={"text": "हाँ", "lang": "hi"})
    dispute = client.post(f"{path}/reply", json={"text": "नहीं, छह सौ", "lang": "hi"}).json()
    assert dispute["status"] == "disputed" and "आपत्ति" in dispute["say"]
    client.patch(f"/api/entries/{draft['id']}", json={"wage": 600})
    path = f"/api/confirm/{send()}"
    assert client.get(path, params={"lang": "en"}).json()["say"].startswith("Hello")
    assert client.get(path, params={"lang": "fr"}).status_code == 422
    assert client.post(f"{path}/reply", json={"text": "yes", "lang": "fr"}).status_code == 422


def test_fresh_workspace_confirms_free_form_name_and_reads_hindi_sentences(client, monkeypatch, tmp_path):
    db.close()
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "fresh.db"))
    assert client.get("/api/status").json()["workers"] == []
    capture = client.post("/api/capture", json={"text": "Kavya Sharma ko छह सौ"}).json()
    [draft] = capture["rows"]
    assert draft["worker_id"] is None and draft["worker_name"] == "Kavya Sharma"
    assert draft["worker_names"] == {"en": "Kavya Sharma", "hi": "काव्य शर्म", "te": "కావ్య శర్మ"}
    assert capture["prompts"]["hi"] == "काव्य शर्म की मज़दूरी छह सौ रुपये।"
    entry_path = f"/api/entries/{draft['id']}"
    assert client.post("/api/entries/send", json={"ids": [draft["id"]]}).status_code == 422
    assert client.patch(entry_path, json={"worker_name": "काव्या शर्मा", "wage": 0}).status_code == 422
    assert client.get("/api/status").json()["workers"] == []
    confirmed = client.patch(entry_path, json={"worker_name": "काव्या शर्मा", "wage": 650}).json()
    assert confirmed["worker_id"] and not confirmed["flag"]
    assert confirmed["prompts"]["hi"] == "काव्या शर्मा की मज़दूरी छह सौ पचास रुपये।"
    sent = client.post("/api/entries/send", json={"ids": [draft["id"]]}).json()
    assert sent["prompts"]["hi"] == confirmed["prompts"]["hi"]
    call_path = f"/api/confirm/{sent['sent'][0]['token']}"
    incoming = client.get(call_path, params={"lang": "hi"}).json()
    assert incoming["worker_name"] == "काव्या शर्मा" and incoming["contractor_name"] == "राजू मेस्त्री"
    assert "काव्या शर्मा" in incoming["say"] and "रुपये" not in incoming["say"]
    prompt = client.post(f"{call_path}/reply", json={"text": "हाँ", "lang": "hi"}).json()["say"]
    assert "काव्या शर्मा, राजू मेस्त्री ने बताया" in prompt
    assert "छह सौ पचास रुपये" in prompt and "गलत है तो नहीं बोलिए।" in prompt
    assert "?" not in prompt
    final = client.post(f"{call_path}/reply", json={"text": "हाँ", "lang": "hi"}).json()
    assert final["status"] == "confirmed" and "काव्या शर्मा" in final["say"] and "छह सौ पचास" in final["say"]


def test_key_automatically_enables_mixed_speech(client, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    assert client.get("/api/status").json()["speech"]["active"] == "sarvam"


def test_mixed_microphone_audio_uses_local_recognizer_without_key(client, monkeypatch):
    monkeypatch.setattr(local_speech, "can_transcribe", lambda: True)

    async def recognise(audio, lang, *, preview):
        assert audio == b"synthetic webm" and lang == "auto" and not preview
        return "నవీన్ కు six hundred, advance एक सौ"

    monkeypatch.setattr(local_speech, "transcribe", recognise)
    assert client.get("/api/status").json()["speech"]["active"] == "local"
    response = client.post("/api/stt", files={"audio": ("audio.webm", b"synthetic webm")}, data={"lang": "auto"})
    assert response.status_code == 200
    [draft] = client.post("/api/capture", json={"text": response.json()["transcript"]}).json()["rows"]
    assert (draft["worker_name"], draft["wage"], draft["advance"]) == ("నవీన్", 600, 100)


def test_microphone_preview_is_redacted_and_creates_no_drafts(client, monkeypatch):
    monkeypatch.setattr(local_speech, "can_transcribe", lambda: True)

    async def recognise(audio, lang, *, preview):
        assert audio == b"partial webm" and lang == "auto" and preview
        return "Ramesh కూలీ सौ rupees. OTP is 4321."

    monkeypatch.setattr(local_speech, "transcribe", recognise)
    result = client.post("/api/stt?preview=true", files={"audio": ("audio.webm", b"partial webm")},
                         data={"lang": "auto"})
    assert result.status_code == 200
    assert result.json() == {"transcript": "Ramesh కూలీ सौ rupees. OTP is [number removed]."}
    assert client.get("/api/entries").json()["entries"] == []


def test_local_recognizer_preserves_phrases_between_language_switches():
    voice = array("h", [1800]) * 32000
    pause = array("h", [0]) * 4000
    recording = voice + pause + voice + pause + voice
    start, first, second, end = local_speech._phrase_boundaries(recording)
    assert start == 0 and 32000 <= first <= 36000
    assert 68000 <= second <= 72000 and end == len(recording)


def test_local_recognizer_strips_long_silence_around_a_phrase():
    quiet = array("h", [0]) * 48000
    voice = array("h", [1800]) * 32000
    padding = array("h", [0]) * 4000
    assert local_speech._trim_long_silence(quiet + voice + quiet) == padding + voice + padding
    assert local_speech._trim_long_silence(padding + voice + padding) == padding + voice + padding


def test_local_recognizer_retries_wage_phrase_only_when_amount_is_missing(monkeypatch, tmp_path):
    phrases = ["रमेश कोली सब rupees.", "Lakshmi 600 rupees.", "Mary wages", "hello"]
    takes = [tmp_path / f"phrase-{i}.wav" for i in range(len(phrases))]
    commands = []

    def decode(decoder, lang, longest, slower):
        assert decoder == "whisper" and lang == "auto"
        assert [take.name for take in slower] == ["phrase-0-slow.wav", "phrase-2-slow.wav"]
        return ["रमेश कोली सौ rupees.", "Mary wages today"]

    monkeypatch.setattr(local_speech, "_run", lambda command, timeout: commands.append(command))
    monkeypatch.setattr(local_speech, "_decode_phrases", decode)
    local_speech._retry_missing_amounts("whisper", 32000, takes, phrases)

    assert len(commands) == 2
    assert phrases == ["रमेश कोली सौ rupees.", "Lakshmi 600 rupees.", "Mary wages", "hello"]


def test_hindi_tts_renders_the_full_prompt_as_one_audio_file(client, monkeypatch):
    monkeypatch.setattr(local_speech, "can_speak_hindi", lambda: True)
    prompt = "नमस्ते काव्या। आपकी मज़दूरी पाँच सौ रुपये है। सही है तो हाँ बोलिए।"

    async def render(text):
        assert text == prompt
        return b"RIFF-complete-audio"

    monkeypatch.setattr(local_speech, "speak_hindi", render)
    result = client.post("/api/tts", json={"text": prompt, "lang": "hi"})
    assert result.headers["content-type"] == "audio/wav"
    assert result.content == b"RIFF-complete-audio"


def test_older_database_keeps_workers_and_wage_rows(client, monkeypatch, tmp_path):
    db.close()
    path = tmp_path / "previous.db"
    old = sqlite3.connect(path)
    with old:
        old.executescript(db.SCHEMA.replace(", draft_name TEXT NOT NULL DEFAULT ''", ""))
        old.execute("INSERT INTO workers VALUES (1, 'Mary', 'en', '[\"మేరీ\"]')")
        old.execute("INSERT INTO workers VALUES (2, 'Nik', 'en', '[]')")
        old.execute("INSERT INTO entries (worker_id, contractor_id, wage) VALUES (1, 1, 100)")
    old.close()
    monkeypatch.setenv("DATABASE_PATH", str(path))
    [entry] = client.get("/api/entries").json()["entries"]
    assert entry["worker_names"]["te"] == "మేరీ" and entry["wage"] == 100
    new = client.post("/api/capture", json={"text": "Nikki 500"}).json()["rows"]
    assert new[0]["worker_name"] == "Nikki" and new[0]["worker_id"] is None


def test_prototype_uses_only_demo_names_and_preserves_older_workers(client, monkeypatch, tmp_path):
    db.close()
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "prototype.db"))
    db.run("INSERT INTO workers (name, lang, aliases) VALUES ('Kavya', 'en', '[]')")
    db.close()
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "1")

    status_data = client.get("/api/status").json()
    assert status_data["demo_roster"] is True
    assert [w["name"] for w in status_data["workers"]] == ["Lakshmi", "Ramesh", "Saraswati", "Imran", "Mary"]
    assert db.one("SELECT name FROM workers WHERE id=1")["name"] == "Kavya"
    text = "Kavya six hundred advance वन्द रूपये लु, OTP is 4321"
    capture = client.post("/api/capture", json={"text": text}).json()
    [draft] = capture["rows"]
    assert draft["worker_id"] is None and (draft["wage"], draft["advance"]) == (600, 100)
    assert capture["transcript"] == text.replace("4321", "[number removed]")
    assert capture["prompts"] == {
        "en": "Heard 600 rupees. Choose a demo worker.",
        "hi": "छह सौ रुपये सुनाई दिए। डेमो कामगार चुनें।",
        "te": "ఆరు వందలు రూపాయలు వినిపించాయి. డెమో కార్మికుడిని ఎంచుకోండి.",
    }
    path = f"/api/entries/{draft['id']}"
    assert client.patch(path, json={"worker_name": "Kavya"}).status_code == 422
    assert client.patch(path, json={"worker_id": 1}).status_code == 422
    assigned = client.patch(path, json={"worker_id": status_data["workers"][0]["id"]}).json()
    assert assigned["worker_name"] == "Lakshmi" and assigned["flag"] == ""
    assert client.post("/api/entries/send", json={"ids": [draft["id"]]}).status_code == 200


def test_individual_send_can_proceed_while_another_wage_needs_review(client, monkeypatch):
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "1")
    text = "Lakshmi six hundred. Ramesh seven hundred. Kavya eight hundred."
    lakshmi, ramesh, unassigned = client.post("/api/capture", json={"text": text}).json()["rows"]
    path = "/api/entries/send"
    assert client.post(path, json={"ids": [lakshmi["id"], ramesh["id"], unassigned["id"]]}).status_code == 422
    individual = client.post(path, json={"ids": [lakshmi["id"]]}).json()
    assert [row["id"] for row in individual["sent"]] == [lakshmi["id"]]
    entries = client.get("/api/entries").json()["entries"]
    assert {row["id"] for row in entries if row["status"] == "draft"} == {ramesh["id"], unassigned["id"]}
    [mary] = [w for w in client.get("/api/status").json()["workers"] if w["name"] == "Mary"]
    assert client.patch(f"/api/entries/{unassigned['id']}", json={"worker_id": mary["id"]}).status_code == 200
    batch = client.post(path, json={"ids": [ramesh["id"], unassigned["id"]]}).json()
    assert [row["id"] for row in batch["sent"]] == [ramesh["id"], unassigned["id"]]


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


def test_sarvam_distinguishes_mixed_capture_from_call_language(client, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "1")
    original_client = speech.httpx.AsyncClient
    requests = []

    async def sarvam(request):
        body = await request.aread()
        requests.append(body)
        if request.url.path == "/speech-to-text":
            return httpx.Response(200, json={"transcript": "पाँच सौ"})
        return httpx.Response(200, json={"audios": ["bXAz"]})

    def fake_client(**kwargs):
        return original_client(transport=httpx.MockTransport(sarvam), **kwargs)

    monkeypatch.setattr(speech.httpx, "AsyncClient", fake_client)
    for lang in ("auto", "hi"):
        result = client.post("/api/stt", files={"audio": ("test.webm", b"test audio")}, data={"lang": lang})
        assert result.json() == {"transcript": "पाँच सौ"}
    assert b"\r\n\r\ncodemix\r\n" in requests[0] and b"\r\n\r\nunknown\r\n" in requests[0]
    assert b"\r\n\r\ntranscribe\r\n" in requests[1] and b"\r\n\r\nhi-IN\r\n" in requests[1]
    assert b'name="keyterms"' in requests[0] and "लक्ष्मी".encode() in requests[0]
    assert b'name="keyterms"' not in requests[1]
    result = client.post("/api/tts", json={"text": "ఐదు వందలు", "lang": "te"})
    assert result.content == b"mp3" and json.loads(requests[2])["language_code"] == "te-IN"


def test_sarvam_transcribes_full_recording_after_duration_error(client, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    original_client = speech.httpx.AsyncClient
    frame_counts = []

    def decode(audio, target):
        assert audio == b"long recording"
        with wave.open(str(target), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x00\x00" * 16000 * 31)

    async def sarvam(request):
        body = await request.aread()
        if b"long recording" in body:
            return httpx.Response(400, json={"message": "Audio duration exceeds the maximum limit of 30 seconds"})
        assert b'filename="audio.wav"' in body
        with wave.open(BytesIO(body[body.index(b"RIFF"):]), "rb") as wav:
            frame_counts.append(wav.getnframes())
        transcript = "Ramesh 700." if len(frame_counts) == 1 else "Mary 500."
        return httpx.Response(200, json={"transcript": transcript})

    def fake_client(**kwargs):
        return original_client(transport=httpx.MockTransport(sarvam), **kwargs)

    monkeypatch.setattr(local_speech, "_decode_audio", decode)
    monkeypatch.setattr(speech.httpx, "AsyncClient", fake_client)
    result = client.post("/api/stt", files={"audio": ("test.webm", b"long recording")}, data={"lang": "auto"})
    assert result.json() == {"transcript": "Ramesh 700. Mary 500."}
    assert frame_counts == [25 * 16000, 6 * 16000]


def test_reset_needs_the_word_reset_and_keeps_a_backup(client, tmp_path, monkeypatch):
    from app import backup
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    client.post("/api/capture", json={"text": "Lakshmi 600"})
    # A stray request, an empty body or the wrong word deletes nothing.
    for body in (None, {}, {"confirm": "yes"}):
        r = client.post("/api/demo/reset", json=body) if body is not None else client.post("/api/demo/reset")
        assert r.status_code == 422
    assert len(client.get("/api/entries").json()["entries"]) == 1
    r = client.post("/api/demo/reset", json={"confirm": "RESET"}).json()
    assert r["removed"] == 1 and r["backup"].startswith("sayslip-")
    assert client.get("/api/entries").json()["entries"] == []
    # The backup can be put back.
    backup.restore(tmp_path / r["backup"])
    assert len(client.get("/api/entries").json()["entries"]) == 1


def test_reset_can_be_turned_off(client, monkeypatch):
    monkeypatch.setenv("ALLOW_DEMO_RESET", "0")
    assert client.post("/api/demo/reset", json={"confirm": "RESET"}).status_code == 403


def _sent_token(client):
    row = client.post("/api/capture", json={"text": "Lakshmi 600, advance 100"}).json()["rows"][0]
    return client.post("/api/entries/send", json={"ids": [row["id"]]}).json()["sent"][0]["token"]


def test_qr_code_for_a_worker_link(client, monkeypatch):
    token = _sent_token(client)
    r = client.get(f"/api/qr/{token}", params={"base": "https://sayslip.example"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert b"<svg" in r.content
    # A base that is not a plain web address is ignored, not embedded.
    assert client.get(f"/api/qr/{token}", params={"base": "javascript:alert(1)"}).status_code == 200
    monkeypatch.setenv("PUBLIC_URL", "https://public.example/")
    assert client.get("/api/status").json()["public_url"] == "https://public.example"
    assert client.get(f"/api/qr/{token}").status_code == 200


def test_qr_code_needs_a_valid_link(client):
    assert client.get("/api/qr/not-a-token").status_code == 404


def test_register_export(client):
    import csv, io
    token = _sent_token(client)
    client.post("/api/capture", json={"text": "Ramesh 700"})            # a draft stays out
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    r = client.get("/api/export.csv")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.text.lstrip("\ufeff"))))
    assert len(rows) == 1
    assert rows[0]["worker"] == "Lakshmi" and rows[0]["wage"] == "600" and rows[0]["advance"] == "100"
    assert rows[0]["status"] == "confirmed" and len(rows[0]["seal_hash"]) == 64
    assert rows[0]["worker_reply"] == "yes"


def test_register_export_neutralises_formulas(client):
    from app.main import _cell
    assert _cell("=SUM(A1)") == "'=SUM(A1)" and _cell("Lakshmi") == "Lakshmi" and _cell(None) == ""


def test_hand_edits_are_checked_like_spoken_lines(client):
    row = client.post("/api/capture", json={"text": "Lakshmi 600"}).json()["rows"][0]
    path = f"/api/entries/{row['id']}"
    assert client.patch(path, json={"wage": 10**30}).status_code == 422
    assert client.patch(path, json={"wage": 2_000_000}).json() == {"error": "Amount is too large"}
    assert client.patch(path, json={"wage": 600.5}).json() == {"error": "Enter whole rupees"}
    # More taken off than earned: flagged, and cannot be sent until corrected.
    assert client.patch(path, json={"advance": 900}).json()["flag"].startswith("Advance, deduction and cash")
    assert client.post("/api/entries/send", json={"ids": [row["id"]]}).status_code == 422
    assert client.patch(path, json={"advance": 100}).json()["flag"] == ""
    assert client.post("/api/entries/send", json={"ids": [row["id"]]}).status_code == 200


def test_oversized_input_is_refused_quickly(client):
    r = client.post("/api/capture", json={"text": "Lakshmi 600 " * 5000})
    assert r.status_code == 413 and "too long" in r.json()["error"]
    assert client.post("/api/capture", json={"text": "Lakshmi 600", "contractor_id": 99}).status_code == 404
    row = client.post("/api/capture", json={"text": "Ramesh 700"}).json()["rows"][0]
    token = client.post("/api/entries/send", json={"ids": [row["id"]]}).json()["sent"][0]["token"]
    assert client.post(f"/api/confirm/{token}/reply", json={"text": "yes " * 20000}).status_code == 200


def test_preview_never_waits_for_a_busy_recognizer(monkeypatch):
    from app import local_speech
    monkeypatch.setattr(local_speech, "_WAIT_FOR_RECOGNIZER", 0.05)
    local_speech._RECOGNIZER.acquire()
    try:
        assert local_speech._transcript(b"audio", "auto", preview=True) == ""
        import pytest
        with pytest.raises(local_speech.SpeechUnavailable):
            local_speech._transcript(b"audio", "auto")
    finally:
        local_speech._RECOGNIZER.release()


def test_pages_load_scripts_from_a_versioned_address(client):
    from app.main import ASSETS
    html = client.get("/contractor").text
    assert f'"{ASSETS}/voice.js"' in html and '"/static/' not in html
    script = client.get(f"{ASSETS}/voice.js")
    assert script.status_code == 200 and "immutable" in script.headers["cache-control"]
    assert client.get(f"{ASSETS}/i18n.js").status_code == 200       # relative imports resolve here too
    assert client.get("/static/voice.js").headers["cache-control"] == "no-cache"
