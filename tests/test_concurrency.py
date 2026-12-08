"""Replies arrive on a thread pool. Simultaneous confirmations must not corrupt the seal chain."""
import threading
from datetime import datetime, timezone

from app import db, service

NAMES = ["Arjun", "Bhavna", "Chitra", "Deepak", "Esha", "Farhan", "Gita", "Harish",
         "Isha", "Jaya", "Kiran", "Latha", "Manoj", "Nisha", "Omkar", "Pooja"]


def _sent_lines():
    for name in NAMES:
        db.run("INSERT INTO workers (name, lang, aliases) VALUES (?, 'en', '[]')", (name,))
    text = ". ".join(f"{name} {500 + 10 * i}" for i, name in enumerate(NAMES))
    rows = service.capture(text, 1)
    assert [r["worker_name"] for r in rows] == NAMES and not any(r["flag"] for r in rows)
    return service.send([r["id"] for r in rows])


def _all_at_once(calls):
    barrier = threading.Barrier(len(calls))
    errors = []

    def run(call):
        barrier.wait()
        try:
            call()
        except Exception as error:  # noqa: BLE001 - collected and asserted below
            errors.append(error)

    threads = [threading.Thread(target=run, args=(call,)) for call in calls]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return errors


def test_many_workers_confirming_at_once_keep_the_chain_valid():
    lines = _sent_lines()
    for line in lines:
        service.reply(line["token"], "yes")                 # consent
    errors = _all_at_once([lambda t=line["token"]: service.reply(t, "haan") for line in lines])
    assert errors == []
    proof = service.verify()
    assert proof == {"sealed": len(NAMES), "ok": True, "problems": []}
    hashes = db.q("SELECT prev_hash, seal_hash FROM seals ORDER BY id")
    assert len({h["prev_hash"] for h in hashes}) == len(NAMES)      # no two seals share a parent


def test_the_same_reply_sent_twice_at_once_seals_one_line_once():
    [line] = service.send([service.capture("Lakshmi 600", 1)[0]["id"]])
    service.reply(line["token"], "yes")
    results = []
    errors = _all_at_once([lambda: results.append(service.reply(line["token"], "yes")) for _ in range(8)])
    assert errors == []
    assert sorted(r["intent"] for r in results) == ["closed"] * 7 + ["yes"]
    assert db.one("SELECT COUNT(*) AS n FROM seals")["n"] == 1
    assert service.verify()["ok"]


def test_disputes_and_seals_at_once_stay_consistent():
    lines = _sent_lines()
    for line in lines:
        service.reply(line["token"], "yes")
    replies = ["yes" if i % 2 else "nahi, aath sau" for i in range(len(lines))]
    errors = _all_at_once([lambda t=line["token"], r=reply: service.reply(t, r) for line, reply in zip(lines, replies)])
    assert errors == []
    statuses = [service.get_entry(line["id"])["status"] for line in lines]
    assert statuses.count("confirmed") == len(lines) // 2 and statuses.count("disputed") == len(lines) // 2
    assert service.verify()["ok"]


def test_wage_day_uses_india_time(monkeypatch):
    # 18:45 UTC on 12 December is 00:15 IST on 13 December.
    monkeypatch.setattr(db, "now", lambda: datetime(2026, 12, 12, 18, 45, tzinfo=timezone.utc))
    [row] = service.capture("Lakshmi 600", 1)
    assert row["day"] == "2026-12-13"
    # 18:15 UTC is 23:45 IST, still the 12th.
    monkeypatch.setattr(db, "now", lambda: datetime(2026, 12, 12, 18, 15, tzinfo=timezone.utc))
    [row] = service.capture("Ramesh 700", 1)
    assert row["day"] == "2026-12-12"


def test_one_line_per_worker_per_india_day(monkeypatch):
    monkeypatch.setattr(db, "now", lambda: datetime(2026, 12, 12, 18, 45, tzinfo=timezone.utc))
    [first] = service.send([service.capture("Lakshmi 600", 1)[0]["id"]])
    monkeypatch.setattr(db, "now", lambda: datetime(2026, 12, 13, 2, 0, tzinfo=timezone.utc))  # 07:30 IST, same day
    [again] = service.capture("Lakshmi 650", 1)
    assert "already has a wage line" in again["flag"]
