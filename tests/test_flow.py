import json
from datetime import timedelta

import pytest

from app import db, service
from app.service import RuleError


def sent(sentence="Lakshmi ki 600, advance 100"):
    e = service.capture(sentence, 1)[0]
    return service.send([e["id"]])[0]


def status(e):
    return service.get_entry(e["id"])["status"]


def test_happy_path_seals():
    e = sent()
    assert service.reply(e["token"], "avunu")["stage"] == "question"
    out = service.reply(e["token"], "avunu")
    assert out["done"] and out["status"] == "confirmed"
    assert service.verify() == {"sealed": 1, "ok": True, "problems": []}


def test_no_consent_never_seals():
    e = sent()
    for _ in range(3):
        service.reply(e["token"], "nahi")
    assert status(e) == "needs_follow_up"


def test_silence_three_times_needs_follow_up():
    e = sent()
    service.reply(e["token"], "haan")
    assert not service.reply(e["token"], "")["done"]
    assert not service.reply(e["token"], "")["done"]
    assert service.reply(e["token"], "")["done"]
    assert status(e) == "needs_follow_up"


def test_dispute_fix_and_read_again():
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "nahi saat sau")
    assert status(e) == "disputed"
    d = db.one("SELECT * FROM disputes WHERE entry_id = ?", (e["id"],))
    assert d["claimed_amount"] == 700 and d["status"] == "open"

    service.edit_entry(e["id"], {"wage": 700})
    again = service.send([e["id"]])[0]
    assert again["token"] != e["token"] and again["status"] == "sent"
    service.reply(again["token"], "haan")
    service.reply(again["token"], "haan")
    assert status(e) == "confirmed"
    assert db.one("SELECT status FROM disputes WHERE entry_id = ?", (e["id"],))["status"] == "resolved"


def test_large_amount_needs_say_back():
    e = sent("Mary 1200")
    service.reply(e["token"], "yes")
    assert service.reply(e["token"], "yes")["stage"] == "sayback"
    assert not service.reply(e["token"], "yes")["done"]          # "yes" alone is not enough
    assert status(e) == "sent"
    assert service.reply(e["token"], "one thousand two hundred")["status"] == "confirmed"


def test_six_digit_wage_survives_capture_and_sayback():
    [draft] = service.capture("Mary wage 100000", 1)
    assert draft["wage"] == 100000 and draft["flag"]
    service.edit_entry(draft["id"], {"wage": 100000})
    [entry] = service.send([draft["id"]])
    service.reply(entry["token"], "yes")
    assert service.reply(entry["token"], "yes")["stage"] == "sayback"
    assert service.reply(entry["token"], "100000 100000 yes")["status"] == "confirmed"


def test_say_back_with_wrong_amount_is_a_dispute():
    e = sent("Mary 1200")
    service.reply(e["token"], "yes")
    service.reply(e["token"], "yes")
    assert service.reply(e["token"], "one thousand")["status"] == "disputed"


def test_state_machine_rejects_forbidden_moves():
    e = sent()
    for bad in ("draft", "escalated", "sent"):
        with pytest.raises(RuleError):
            service.move(service.get_entry(e["id"]), bad)
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    for anything in service.ALLOWED:
        with pytest.raises(RuleError):
            service.move(service.get_entry(e["id"]), anything)


def test_sealed_entry_cannot_be_edited_or_resent():
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    with pytest.raises(RuleError):
        service.edit_entry(e["id"], {"wage": 100})
    with pytest.raises(RuleError):
        service.send([e["id"]])
    assert service.reply(e["token"], "nahi")["intent"] == "closed"
    assert status(e) == "confirmed"


def test_database_refuses_changes_to_a_seal():
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    with pytest.raises(Exception, match="append-only"):
        db.run("UPDATE seals SET seal_hash = 'x'")
    with pytest.raises(Exception, match="append-only"):
        db.run("DELETE FROM seals")


@pytest.mark.parametrize("field", ["wage", "advance", "deduction", "paid_today", "day", "worker_id", "reply"])
def test_any_changed_field_breaks_the_hash(field):
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    s = db.one("SELECT * FROM seals")
    record = json.loads(s["record"])
    record[field] = "tampered" if field in ("day", "reply") else record[field] + 1
    assert service.seal_hash(record) != s["seal_hash"]


def test_editing_a_sealed_amount_is_detected():
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    db.run("UPDATE entries SET wage = 100 WHERE id = ?", (e["id"],))   # someone goes around the app
    assert not service.verify()["ok"]


def test_flagged_rows_cannot_be_sent():
    e = service.capture("Suresh ko 500", 1)[0]
    with pytest.raises(RuleError):
        service.send([e["id"]])


def test_adjustment_edit_preserves_ambiguous_wage_flag():
    [draft] = service.capture("Lakshmi 700 800", 1)
    entry_id = draft["id"]
    edited = service.edit_entry(entry_id, {"advance": 0})
    assert edited["flag"] == draft["flag"] and "More than one amount" in edited["flag"]
    with pytest.raises(RuleError):
        service.send([entry_id])

    assert not service.edit_entry(entry_id, {"wage": 800})["flag"]
    assert service.send([entry_id])[0]["wage"] == 800


def test_edit_rechecks_combined_adjustments_and_clears_flag_after_correction():
    [draft] = service.capture("Lakshmi ki 500", 1)
    entry_id = draft["id"]
    assert "more than the wage" in service.edit_entry(entry_id, {"advance": 5000})["flag"]
    with pytest.raises(RuleError):
        service.send([entry_id])

    edited = service.edit_entry(entry_id, {"wage": 500, "advance": 200, "deduction": 150, "paid_today": 151})
    assert "more than the wage" in edited["flag"]
    assert not service.edit_entry(entry_id, {"paid_today": 150})["flag"]
    assert service.send([entry_id])[0]["status"] == "sent"


def test_send_rejects_preexisting_overpay_without_a_flag():
    [draft] = service.capture("Lakshmi ki 500", 1)
    db.run("UPDATE entries SET advance = 5000 WHERE id = ?", (draft["id"],))
    with pytest.raises(RuleError, match="more than the wage"):
        service.send([draft["id"]])
    assert status(draft) == "draft"


def test_capture_keeps_both_new_drafts_and_replaces_previous_capture():
    [old] = service.capture("Lakshmi 450", 1)
    drafts = service.capture("Lakshmi 500, Lakshmi 600", 1)
    assert len(drafts) == 2
    assert [service.get_entry(row["id"])["wage"] for row in drafts] == [500, 600]
    with pytest.raises(RuleError, match="Entry not found"):
        service.get_entry(old["id"])
    with pytest.raises(RuleError, match="more than one wage line"):
        service.send([row["id"] for row in drafts])
    assert all(status(row) == "draft" for row in drafts)


@pytest.mark.parametrize("worker_id", [1, 9999])
def test_edit_rejects_invalid_worker_before_updating_entry(worker_id):
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "haan")
    draft = service.capture("Suresh ko 500", 1)[0]

    with pytest.raises(RuleError):
        service.edit_entry(draft["id"], {"wage": 700, "worker_id": worker_id})

    assert service.get_entry(draft["id"]) == draft
    with pytest.raises(RuleError):
        service.send([draft["id"]])


def test_send_rejects_two_drafts_for_same_worker_before_sending_either():
    first = service.capture("Lakshmi 600", 1)[0]
    second = service.capture("Suresh 500", 1)[0]
    service.edit_entry(second["id"], {"worker_id": first["worker_id"]})

    with pytest.raises(RuleError):
        service.send([first["id"], second["id"]])

    assert status(first) == status(second) == "draft"


def test_link_expires(monkeypatch):
    e = sent()
    real = db.now()
    monkeypatch.setattr(db, "now", lambda: real + timedelta(hours=25))
    with pytest.raises(RuleError) as err:
        service.reply(e["token"], "haan")
    assert err.value.code == 410


def test_escalation_after_48_hours(monkeypatch):
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "nahi")
    assert service.escalate() == 0
    real = db.now()
    monkeypatch.setattr(db, "now", lambda: real + timedelta(hours=49))
    assert service.escalate() == 1
    assert status(e) == "escalated"
    assert service.dashboard()["contractors"][0]["counts"]["escalated"] == 1


def test_balance_counts_only_sealed_days():
    a = sent("Lakshmi ki 600, advance 100, 200 diya")
    assert service.balance(1) == 0
    service.reply(a["token"], "haan")
    out = service.reply(a["token"], "mera kitna baaki hai")
    assert out["intent"] == "balance" and not out["done"]
    service.reply(a["token"], "haan")
    assert service.balance(1) == 300


def test_id_numbers_are_never_stored():
    e = sent()
    service.reply(e["token"], "haan")
    service.reply(e["token"], "mera aadhaar 1234 5678 9012 hai")
    stored = " ".join(r["detail"] for r in db.q("SELECT detail FROM audit_log"))
    assert "5678" not in stored and "[number removed]" in stored


@pytest.mark.parametrize("transcript,expected", [
    ("otp is 4321", "otp is [number removed]"),
    ("PIN: १२३४५", "PIN: [number removed]"),
    ("acct 98765 43210", "acct [number removed]"),
    ("account no. 9876-5432", "account no. [number removed]"),
    ("account no. 123456", "account no. [number removed]"),
    ("mera aadhaar 1234 5678 9012", "mera aadhaar [number removed]"),
    ("1234567890", "[number removed]"),
    ("ref 98765-43210", "ref [number removed]"),
    ("5000 2000", "5000 2000"),
    ("Raju wage 100000", "Raju wage 100000"),
    ("12000 12000 haan", "12000 12000 haan"),
])
def test_redact(transcript, expected):
    assert service.redact(transcript) == expected


def test_short_codes_and_account_groups_are_removed_before_logging():
    e = sent()
    result = service.reply(e["token"], "otp is 4321 and acct 98765 43210")
    assert result["heard"] == "otp is [number removed] and acct [number removed]"
    log = db.one("SELECT detail FROM audit_log WHERE event LIKE 'reply:%'")
    assert log["detail"] == result["heard"]


def test_dashboard_counts_match_database():
    a, b = sent("Lakshmi 600"), sent("Ramesh 700")
    for t in (a, b):
        service.reply(t["token"], "haan")
    service.reply(a["token"], "haan")
    service.reply(b["token"], "nahi")
    counts = service.dashboard()["contractors"][0]["counts"]
    assert (counts["confirmed"], counts["disputed"], counts["sent"]) == (1, 1, 0)
