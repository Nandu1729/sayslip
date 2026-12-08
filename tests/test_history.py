"""The worker's wage history on her own link."""
from datetime import datetime, timedelta, timezone

import pytest

from app import db, service
from app.service import RuleError


def _day(monkeypatch, n):
    when = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc) + timedelta(days=n)
    monkeypatch.setattr(db, "now", lambda: when)


def _line(text, *replies):
    [e] = service.send([service.capture(text, 1)[0]["id"]])
    for reply in replies:
        service.reply(e["token"], reply)
    return e


def test_history_lists_sealed_and_disputed_days_and_what_is_owed(monkeypatch):
    _day(monkeypatch, 0)
    _line("Lakshmi 600, advance 100", "yes", "yes")                 # sealed, owed 500
    _day(monkeypatch, 1)
    _line("Lakshmi 700", "yes", "nahi, aath sau")                     # disputed, claims 800
    _day(monkeypatch, 2)
    today = _line("Lakshmi 650, 50 paid", "yes", "haan")               # sealed, owed 600
    _line("Ramesh 900", "yes", "yes")                                  # someone else: never shown

    h = service.history(today["token"], "en")
    assert [(d["day"], d["wage"], d["status"]) for d in h["days"]] == [
        ("2026-12-12", 650, "confirmed"), ("2026-12-11", 700, "disputed"), ("2026-12-10", 600, "confirmed")]
    assert h["days"][1]["claimed_amount"] == 800
    assert [d["current"] for d in h["days"]] == [True, False, False]
    assert (h["sealed_days"], h["sealed_total"], h["disputed_days"], h["owed"]) == (2, 1250, 1, 1100)
    assert h["say"] == "The balance owed to you is 1100 rupees."


@pytest.mark.parametrize("lang,words", [("hi", "रुपये"), ("te", "రూపాయలు")])
def test_history_speaks_the_balance_in_the_call_language(lang, words):
    e = _line("Mary 800", "yes", "yes")
    assert words in service.history(e["token"], lang)["say"]


def test_history_waits_until_the_call_is_over():
    e = _line("Lakshmi 600")
    with pytest.raises(RuleError, match="Finish the call first"):
        service.history(e["token"])
    service.reply(e["token"], "yes")                                   # consent only: still in the call
    with pytest.raises(RuleError):
        service.history(e["token"])


def test_history_stays_with_this_contractor_and_skips_drafts():
    e = _line("Lakshmi 600", "yes", "yes")
    service.capture("Lakshmi 999", 2)                                  # another contractor's draft
    service.send([service.capture("Lakshmi 500", 2)[0]["id"]])
    assert [d["wage"] for d in service.history(e["token"])["days"]] == [600]


def test_history_endpoint(client):
    row = client.post("/api/capture", json={"text": "Lakshmi 600"}).json()["rows"][0]
    token = client.post("/api/entries/send", json={"ids": [row["id"]]}).json()["sent"][0]["token"]
    assert client.get(f"/api/confirm/{token}/history").status_code == 409
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    h = client.get(f"/api/confirm/{token}/history", params={"lang": "te"}).json()
    assert h["owed"] == 600 and h["days"][0]["status"] == "confirmed" and "రూపాయలు" in h["say"]
    assert client.get("/api/confirm/not-a-token/history").status_code == 404


def test_sample_past_days_are_real_sealed_lines(client, monkeypatch):
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "1")
    added = client.post("/api/demo/history").json()["added"]
    assert added == 30
    assert client.post("/api/demo/history").json()["added"] == 0            # idempotent
    assert client.get("/api/verify").json() == {"sealed": 30, "ok": True, "problems": []}
    rows = client.get("/api/entries").json()["entries"]
    assert all(r["status"] == "confirmed" for r in rows)
    ramesh = [r for r in rows if r["worker_name"] == "Ramesh"]
    assert sorted(r["wage"] for r in ramesh).count(800) == 1                # the fixed dispute
    # Today's line still works as usual and its history shows the past days.
    row = client.post("/api/capture", json={"text": "Ramesh 700"}).json()["rows"][0]
    token = client.post("/api/entries/send", json={"ids": [row["id"]]}).json()["sent"][0]["token"]
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    client.post(f"/api/confirm/{token}/reply", json={"text": "yes"})
    h = client.get(f"/api/confirm/{token}/history").json()
    assert len(h["days"]) == 7 and h["sealed_days"] == 7
    assert any(d["claimed_amount"] == 800 for d in h["days"])


def test_sample_past_days_need_the_demo_roster(client):
    assert client.post("/api/demo/history").status_code == 403


def test_contractor_list_hides_sealed_past_days(client, monkeypatch):
    monkeypatch.setenv("DEMO_ROSTER_ONLY", "1")
    client.post("/api/demo/history")
    client.post("/api/capture", json={"text": "Lakshmi 600"})
    current = client.get("/api/entries", params={"current": True}).json()["entries"]
    assert [(r["worker_name"], r["status"]) for r in current] == [("Lakshmi", "draft")]
    assert len(client.get("/api/entries").json()["entries"]) == 31
