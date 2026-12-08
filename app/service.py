"""Business rules: the status machine, the worker conversation, sealing, disputes."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from . import db
from .extraction import OVERPAY_FLAG, adjustments_exceed_wage, extract_rows
from .intents import classify
from .names import clean_name, localized_name, localized_names, script_of, valid_name
from .normaliser import spoken_amount

TEMPLATES = json.loads(
    (Path(__file__).resolve().parent.parent / "config" / "templates.json").read_text("utf8"))

ALLOWED = {
    "draft": {"sent"},
    "sent": {"confirmed", "disputed", "needs_follow_up"},
    "disputed": {"sent", "escalated"},
    "escalated": {"sent"},
    "needs_follow_up": {"sent"},
    "confirmed": set(),          # sealed: nothing may follow
}
MAX_UNCLEAR = 3        # ask, repeat twice, then stop
MAX_CANNOT_TALK = 3
MAX_AMOUNT = 1_000_000  # rupees; anything larger is a typing mistake, not a day's wage
MONEY_FIELDS = ("wage", "advance", "deduction", "paid_today")

_SHORT_CODE = re.compile(r"(\b(?:otp|pin|code)\b(?:\s+is\b)?[\s:=#-]+)\d{4,6}\b", re.I)
_LABELED_ID = re.compile(
    r"(\b(?:acct|account|aadhaar|aadhar|id|phone|mobile|ref)\b"
    r"(?:\s+(?:number|no\.?))?(?:\s+is\b)?[\s:=#-]+)"
    r"(?:\d+(?:[ \t-]+\d+)+|\d{6,})\b", re.I)
# Space-separated amounts can be distinct wages. Only mask unlabeled runs
# with an identifier-like format, such as a three-group Aadhaar number.
_LONG_NUMBER = re.compile(r"\b\d{4}(?:[\s-]+\d{4}){2}\b|\b(?=(?:\d-*){10})\d+(?:-\d+)+\b|\b\d{9,}\b")


class RuleError(Exception):
    """A request that breaks a product rule. Becomes an HTTP 4xx."""
    def __init__(self, message: str, code: int = 409):
        super().__init__(message)
        self.code = code


def setting(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def redact(text: str) -> str:
    """Mask recognizable IDs, OTPs and account numbers in a transcript."""
    text = _LABELED_ID.sub(r"\1[number removed]", text or "")
    text = _LONG_NUMBER.sub("[number removed]", text)
    return _SHORT_CODE.sub(r"\1[number removed]", text)


# --- entries -----------------------------------------------------------------

def get_entry(entry_id: int) -> dict:
    e = db.one("""SELECT e.*, COALESCE(w.name, NULLIF(e.draft_name, '')) AS worker_name,
                         w.lang AS worker_lang, w.aliases AS worker_aliases,
                         c.name AS contractor_name
                  FROM entries e LEFT JOIN workers w ON w.id = e.worker_id
                  LEFT JOIN contractors c ON c.id = e.contractor_id WHERE e.id = ?""", (entry_id,))
    if not e:
        raise RuleError("Entry not found", 404)
    return e


def move(entry: dict, new_status: str, detail: str = "") -> None:
    if new_status not in ALLOWED.get(entry["status"], set()):
        raise RuleError(f"Cannot move an entry from {entry['status']} to {new_status}")
    db.run("UPDATE entries SET status = ? WHERE id = ?", (new_status, entry["id"]))
    db.log(entry["id"], f"{entry['status']}->{new_status}", detail)
    entry["status"] = new_status


def transcript_score(transcript: str) -> int:
    """How usable a transcript is as wage rows: complete rows count most, flagged ones less."""
    score = 0
    for row in extract_rows(redact(transcript or ""), db.selectable_workers(), by_sound=db.demo_roster()):
        if row["worker_id"] and row["wage"]:
            score += 2 if row["flag"] else 4
        elif row["worker_id"] or row["wage"]:
            score += 1
    return score


def better_transcript(offline: str, browser: str) -> tuple[str, str]:
    """Two recognizers heard the same recording. Keep the one that gives better wage rows.
    A tie keeps the server text, which handles mixed languages."""
    offline, browser = (offline or "").strip(), (browser or "").strip()
    if not browser:
        return offline, "server"
    if not offline or transcript_score(browser) > transcript_score(offline):
        return browser, "browser"
    return offline, "server"


def capture(transcript: str, contractor_id: int, day: str | None = None) -> list[dict]:
    """Save a spoken wage sentence as draft rows."""
    transcript = redact(transcript).strip()
    if not transcript:
        raise RuleError("Nothing was heard. Hold the button and speak.", 422)
    day = day or db.today()
    out = []
    seen_workers = set()
    rows = extract_rows(transcript, db.selectable_workers(), by_sound=db.demo_roster())
    with db.transaction():
        for row in rows:
            worker_id = row["worker_id"]
            if worker_id:
                if worker_id not in seen_workers:
                    # Replace older drafts once per worker, keeping all rows in this capture.
                    db.run("DELETE FROM entries WHERE worker_id=? AND day=? AND contractor_id=? "
                           "AND status='draft'", (worker_id, day, contractor_id))
                    seen_workers.add(worker_id)
                done = db.one("SELECT id FROM entries WHERE worker_id=? AND day=? AND contractor_id=? "
                              "AND status!='draft'", (worker_id, day, contractor_id))
                if done:
                    row["flag"] = f"{row['worker_name']} already has a wage line for today."
            eid = db.run(
                "INSERT INTO entries (contractor_id, worker_id, day, wage, advance, deduction, "
                "paid_today, flag, transcript, created_at, draft_name) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (contractor_id, worker_id, day, row["wage"], row["advance"], row["deduction"],
                 row["paid_today"], row["flag"], transcript, db.iso(), row["worker_name"] if not worker_id else ""))
            db.log(eid, "captured", transcript)
            out.append(get_entry(eid))
    return out


def _validate_worker(e: dict, worker_id: int | None) -> None:
    worker = db.one("SELECT name FROM workers WHERE id = ?", (worker_id,))
    if worker is None:
        raise RuleError("Pick an existing worker", 422)
    if (db.demo_roster() and (e["status"] == "draft" or worker_id != e["worker_id"])
            and worker["name"].casefold() not in db.DEMO_NAMES):
        raise RuleError("Choose a demo worker", 422)
    if db.one("SELECT id FROM entries WHERE worker_id=? AND day=? AND contractor_id=? "
              "AND status!='draft' AND id!=?", (worker_id, e["day"], e["contractor_id"], e["id"])):
        raise RuleError(f"{worker['name']} already has a wage line for this day")


def worker_names(e: dict) -> dict[str, str]:
    return localized_names(e["worker_name"], tuple(json.loads(e.get("worker_aliases") or "[]")))


def _confirm_worker_name(name: str) -> int:
    name = clean_name(name)
    if not valid_name(name):
        raise RuleError("Enter a valid worker name", 422)
    workers = db.selectable_workers()
    for worker in workers:
        if clean_name(worker["name"]).casefold() == name.casefold():
            return worker["id"]
    aliases = [worker for worker in workers if name.casefold() in worker["aliases"]]
    if len(aliases) == 1:
        return aliases[0]["id"]
    if db.demo_roster():
        raise RuleError("Choose a demo worker", 422)
    return db.run("INSERT INTO workers (name, lang, aliases) VALUES (?,?,?)", (name, script_of(name), "[]"))


def edit_entry(entry_id: int, changes: dict) -> dict:
    with db.transaction():
        e = get_entry(entry_id)
        if e["status"] not in ("draft", "disputed", "escalated", "needs_follow_up"):
            raise RuleError(f"A {e['status']} entry cannot be edited")
        wanted = {k: v for k, v in changes.items()
                  if k in MONEY_FIELDS + ("worker_id",) and v is not None}
        if any(v != v or abs(v) > MAX_AMOUNT * 1000 for v in wanted.values()):
            raise RuleError("Amount is too large", 422)
        if any(v != int(v) for v in wanted.values()):
            raise RuleError("Enter whole rupees", 422)
        fields = {k: int(v) for k, v in wanted.items()}
        if changes.get("worker_name") is not None:
            if e["status"] != "draft":
                raise RuleError("Only draft worker names can be changed", 422)
            fields["worker_id"] = _confirm_worker_name(changes["worker_name"])
        if not fields:
            return e
        if any(v < 0 for v in fields.values()):
            raise RuleError("Amounts cannot be negative", 422)
        worker_id = fields.get("worker_id", e["worker_id"])
        if worker_id is not None:
            _validate_worker(e, worker_id)
        if (changes.get("worker_name") is not None or changes.get("worker_id") is not None) and not fields.get("wage", e["wage"]):
            raise RuleError("Enter the worker's wage before confirming", 422)
        assignments = ", ".join(f"{k} = ?" for k in fields)
        money = {f: fields.get(f, e[f]) for f in MONEY_FIELDS}
        if any(v > MAX_AMOUNT for v in money.values()):
            raise RuleError("Amount is too large", 422)
        flag = e["flag"]
        if flag == OVERPAY_FLAG or (worker_id is not None and ("wage" in fields or "worker_id" in fields)):
            flag = ""
        if not flag and adjustments_exceed_wage(e | fields):
            # A correction typed by hand gets the same check as a spoken line.
            flag = OVERPAY_FLAG
        db.run(f"UPDATE entries SET {assignments}, flag = ? WHERE id = ?", (*fields.values(), flag, entry_id))
        db.log(entry_id, "edited", json.dumps(fields))
        return get_entry(entry_id)


def delete_draft(entry_id: int) -> None:
    with db.transaction():
        if get_entry(entry_id)["status"] != "draft":
            raise RuleError("Only drafts can be deleted")
        db.run("DELETE FROM entries WHERE id = ?", (entry_id,))


def send(entry_ids: list[int]) -> list[dict]:
    """Move drafts (or fixed disputes) to sent and issue one private link each."""
    with db.transaction():
        entries = [get_entry(i) for i in entry_ids]
        batch = {}
        for e in entries:
            if not e["worker_id"] or e["flag"] or not e["wage"]:
                raise RuleError(f"Fix the flagged row for {e['worker_name'] or 'unknown worker'} first", 422)
            if adjustments_exceed_wage(e):
                raise RuleError(OVERPAY_FLAG, 422)
            if "sent" not in ALLOWED.get(e["status"], set()):
                raise RuleError(f"A {e['status']} entry cannot be sent")
            _validate_worker(e, e["worker_id"])
            key = (e["worker_id"], e["day"], e["contractor_id"])
            if batch.setdefault(key, e["id"]) != e["id"]:
                raise RuleError(f"{e['worker_name']} has more than one wage line in this batch")
        ttl = timedelta(hours=setting("LINK_TTL_HOURS", 24))
        for e in entries:
            move(e, "sent")
            db.run("UPDATE entries SET token=?, token_expires=?, stage='consent', unclear_count=0, "
                   "cannot_talk_count=0, sent_at=? WHERE id=?",
                   (secrets.token_urlsafe(12), db.iso(db.now() + ttl), db.iso(), e["id"]))
            db.run("UPDATE disputes SET status='resolved', resolved_at=? "
                   "WHERE entry_id=? AND status IN ('open','escalated')", (db.iso(), e["id"]))
        return [get_entry(e["id"]) for e in entries]


# --- what the worker hears ---------------------------------------------------

def line(lang: str, key: str, **values) -> str:
    return TEMPLATES.get(lang, TEMPLATES["en"])[key].format(**{
        field: spoken_amount(value, lang) if isinstance(value, int) else value
        for field, value in values.items()
    })


def readback(entries: list[dict], lang: str) -> str:
    demo = db.demo_roster()
    return " ".join(
        " ".join([
            line(lang, "unassigned_readback", wage=e["wage"]) if demo and not e["worker_id"]
            else line(lang, "readback", name=worker_names(e)[lang], wage=e["wage"]),
            # Say every amount on the row, so the contractor hears the advance too.
            *(line(lang, key, **{field: e[field]})
              for field, key in (("advance", "q_advance"), ("deduction", "q_deduction"),
                                 ("paid_today", "q_paid"))
              if e.get(field) and not (demo and not e["worker_id"]))])
        for e in entries
    )


def question(e: dict, lang: str | None = None) -> str:
    lang = lang or e["worker_lang"]
    parts = [line(lang, "q_wage", name=worker_names(e)[lang],
                  contractor=localized_name(e["contractor_name"] or "", lang), wage=e["wage"])]
    if e["advance"]:
        parts.append(line(lang, "q_advance", advance=e["advance"]))
    if e["deduction"]:
        parts.append(line(lang, "q_deduction", deduction=e["deduction"]))
    if e["paid_today"]:
        parts.append(line(lang, "q_paid", paid_today=e["paid_today"]))
    parts.append(line(lang, "q_ask"))
    return " ".join(parts)


def prompt_for(e: dict, lang: str | None = None) -> str:
    lang = lang or e["worker_lang"]
    if e["stage"] == "consent":
        return line(lang, "consent", name=worker_names(e)[lang])
    if e["stage"] == "sayback":
        return line(lang, "sayback")
    return question(e, lang)


def entry_by_token(token: str) -> dict:
    row = db.one("SELECT id, token_expires FROM entries WHERE token = ?", (token,))
    if not row:
        raise RuleError("This link is not valid", 404)
    if datetime.fromisoformat(row["token_expires"]) < db.now():
        raise RuleError("This link has expired. Ask the contractor to send it again.", 410)
    return get_entry(row["id"])


HISTORY_DAYS = 30


def history(token: str, lang: str | None = None) -> dict:
    """The worker's own wage days with this contractor: sealed, disputed and waiting.

    Only shown after the current call has ended, so amounts are never on screen before
    the worker has said she can talk freely.
    """
    e = entry_by_token(token)
    if e["status"] == "sent":
        raise RuleError("Finish the call first", 409)
    lang = lang or e["worker_lang"]
    days = db.q("""SELECT e.id, e.day, e.wage, e.advance, e.deduction, e.paid_today, e.status,
                          (SELECT d.claimed_amount FROM disputes d WHERE d.entry_id = e.id
                           ORDER BY d.id DESC LIMIT 1) AS claimed_amount
                   FROM entries e
                   WHERE e.worker_id = ? AND e.contractor_id = ? AND e.status != 'draft'
                   ORDER BY e.day DESC, e.id DESC LIMIT ?""",
                (e["worker_id"], e["contractor_id"], HISTORY_DAYS))
    sealed = [d for d in days if d["status"] == "confirmed"]
    owed = sum(d["wage"] - d["advance"] - d["deduction"] - d["paid_today"] for d in sealed)
    return {
        "worker_names": worker_names(e),
        "days": [{k: v for k, v in d.items() if k != "id"} | {"current": d["id"] == e["id"]} for d in days],
        "sealed_days": len(sealed),
        "sealed_total": sum(d["wage"] for d in sealed),
        "disputed_days": sum(d["status"] in ("disputed", "escalated") for d in days),
        "owed": owed,
        "say": line(lang, "balance", balance=max(owed, 0)),
    }


def seed_demo_history(contractor_id: int = 1, days: int = 6) -> int:
    """Past wage days for the demo workers, made through the real flow.

    Every line is sent, answered and sealed the normal way, so Verify still passes. One
    day shows a dispute the contractor fixed. Days that already have a line are skipped.
    """
    from datetime import date
    workers = [w for w in db.selectable_workers() if w["name"].casefold() in db.DEMO_NAMES][:5]
    rates = [600, 700, 550, 800, 900]
    today = date.fromisoformat(db.today())
    added = 0
    with db.transaction():
        for back in range(days, 0, -1):
            day = (today - timedelta(days=back)).isoformat()
            for i, worker in enumerate(workers):
                if db.one("SELECT id FROM entries WHERE worker_id=? AND day=? AND contractor_id=?",
                          (worker["id"], day, contractor_id)):
                    continue
                advance = 100 if (back + i) % 3 == 0 else 0
                entry_id = db.run(
                    "INSERT INTO entries (contractor_id, worker_id, day, wage, advance, transcript, created_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (contractor_id, worker["id"], day, rates[i % len(rates)], advance,
                     "sample past day", db.iso()))
                [line] = send([entry_id])
                reply(line["token"], "yes")
                if back == 3 and i == 1:
                    reply(line["token"], "nahi, aath sau")
                    edit_entry(entry_id, {"wage": 800})
                    [line] = send([entry_id])
                    reply(line["token"], "yes")
                reply(line["token"], "yes")
                added += 1
    return added


def balance(worker_id: int) -> int:
    """Money still owed to the worker across her sealed wage days."""
    row = db.one("SELECT COALESCE(SUM(wage - advance - deduction - paid_today), 0) AS b "
                 "FROM entries WHERE worker_id = ? AND status = 'confirmed'", (worker_id,))
    return int(row["b"]) if row else 0


def reply(token: str, text: str, lang: str | None = None) -> dict:
    """One spoken reply from the worker. Returns what to say next.

    The whole reply is one transaction: two replies to the same line, or replies from
    several workers at once, are applied one after another, never interleaved.
    """
    with db.transaction():
        return _reply(token, text, lang)


def _reply(token: str, text: str, lang: str | None) -> dict:
    e = entry_by_token(token)
    lang = lang or e["worker_lang"]
    text = redact(text).strip()

    def result(say: str, done: bool, intent: str) -> dict:
        fresh = get_entry(e["id"])
        return {"say": say, "done": done, "intent": intent, "heard": text,
                "status": fresh["status"], "stage": fresh["stage"]}

    if e["status"] != "sent":
        return result("", True, "closed")

    intent = classify(text, e["wage"])
    db.log(e["id"], f"reply:{e['stage']}:{intent.kind}", text)

    if intent.kind == "balance":
        owed = line(lang, "balance", balance=balance(e["worker_id"]))
        return result(f"{owed} {prompt_for(e, lang)}", False, "balance")

    if intent.kind in ("unclear", "silence"):
        count = e["unclear_count"] + 1
        db.run("UPDATE entries SET unclear_count = ? WHERE id = ?", (count, e["id"]))
        if count >= MAX_UNCLEAR:
            move(e, "needs_follow_up", "no clear answer")
            return result(line(lang, "follow_up"), True, intent.kind)
        return result(f"{line(lang, 'repeat')} {prompt_for(e, lang)}", False, intent.kind)

    if e["stage"] == "consent":
        if intent.kind == "yes":
            db.run("UPDATE entries SET stage='question', unclear_count=0 WHERE id=?", (e["id"],))
            return result(question(e, lang), False, "yes")
        count = e["cannot_talk_count"] + 1
        db.run("UPDATE entries SET cannot_talk_count = ? WHERE id = ?", (count, e["id"]))
        if count >= MAX_CANNOT_TALK:
            move(e, "needs_follow_up", "could not talk freely")
            return result(line(lang, "follow_up"), True, "cannot_talk")
        return result(line(lang, "cannot_talk"), True, "cannot_talk")

    if intent.kind in ("no", "corrected_amount"):
        _dispute(e, intent.amount, text)
        return result(line(lang, "disputed"), True, intent.kind)

    # A clear yes.
    if e["stage"] == "question" and e["wage"] > setting("SAYBACK_LIMIT", 1000):
        db.run("UPDATE entries SET stage='sayback', unclear_count=0 WHERE id=?", (e["id"],))
        return result(line(lang, "sayback"), False, "yes")
    if e["stage"] == "sayback" and intent.amount != e["wage"]:
        # "Yes" is not enough here: she has to say the amount herself.
        count = e["unclear_count"] + 1
        db.run("UPDATE entries SET unclear_count = ? WHERE id = ?", (count, e["id"]))
        if count >= MAX_UNCLEAR:
            move(e, "needs_follow_up", "amount not said back")
            return result(line(lang, "follow_up"), True, "unclear")
        return result(f"{line(lang, 'repeat')} {line(lang, 'sayback')}", False, "unclear")

    seal(e, text)
    return result(line(lang, "sealed", name=worker_names(e)[lang], wage=e["wage"]), True, "yes")


def _dispute(e: dict, amount: int | None, text: str) -> None:
    move(e, "disputed", text)
    db.run("INSERT INTO disputes (entry_id, claimed_amount, reply_transcript, created_at) "
           "VALUES (?,?,?,?)", (e["id"], amount, text, db.iso()))


# --- sealing -----------------------------------------------------------------

def canonical(record: dict) -> str:
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def seal_hash(record: dict) -> str:
    return hashlib.sha256(canonical(record).encode("utf8")).hexdigest()


def seal(e: dict, reply_text: str) -> str:
    """Seal a confirmed line. Each seal includes the hash of the one before it.

    Reading the previous hash and writing the new seal happen in one transaction,
    so two lines sealed at the same moment can never chain to the same parent.
    """
    with db.transaction():
        return _seal(e, reply_text)


def _seal(e: dict, reply_text: str) -> str:
    last = db.one("SELECT seal_hash FROM seals ORDER BY id DESC LIMIT 1")
    record = {"entry_id": e["id"], "worker_id": e["worker_id"],
              "contractor_id": e["contractor_id"], "day": e["day"],
              **{f: e[f] for f in MONEY_FIELDS},
              "reply": reply_text, "sealed_at": db.iso(),
              "prev_hash": last["seal_hash"] if last else ""}
    digest = seal_hash(record)
    move(e, "confirmed", "sealed")
    db.run("INSERT INTO seals (entry_id, record, sealed_at, prev_hash, seal_hash) VALUES (?,?,?,?,?)",
           (e["id"], canonical(record), record["sealed_at"], record["prev_hash"], digest))
    return digest


def verify() -> dict:
    """Recompute every seal. Any edited amount or broken chain shows up here."""
    problems, prev = [], ""
    seals = db.q("SELECT * FROM seals ORDER BY id")
    for s in seals:
        record = json.loads(s["record"])
        if seal_hash(record) != s["seal_hash"]:
            problems.append({"entry_id": s["entry_id"], "problem": "sealed record was altered"})
        if record["prev_hash"] != prev:
            problems.append({"entry_id": s["entry_id"], "problem": "chain is broken"})
        entry = db.one("SELECT * FROM entries WHERE id = ?", (s["entry_id"],))
        if not entry or any(entry[f] != record[f] for f in MONEY_FIELDS) or entry["status"] != "confirmed":
            problems.append({"entry_id": s["entry_id"], "problem": "entry no longer matches its seal"})
        prev = s["seal_hash"]
    return {"sealed": len(seals), "ok": not problems, "problems": problems}


# --- builder view ------------------------------------------------------------

def dashboard() -> dict:
    contractors = []
    for c in db.q("SELECT * FROM contractors ORDER BY id"):
        counts = {s: 0 for s in ("confirmed", "disputed", "sent", "needs_follow_up", "escalated")}
        for row in db.q("SELECT status, COUNT(*) AS n FROM entries WHERE contractor_id = ? "
                        "AND status != 'draft' GROUP BY status", (c["id"],)):
            counts[row["status"]] = row["n"]
        contractors.append({**c, "names": localized_names(c["name"]), "counts": counts})
    disputes = db.q("""SELECT d.*, e.wage, e.advance, e.deduction, e.paid_today, e.day,
                              e.transcript, e.status AS entry_status,
                              w.name AS worker_name, w.aliases AS worker_aliases, c.name AS contractor_name
                       FROM disputes d JOIN entries e ON e.id = d.entry_id
                       JOIN workers w ON w.id = e.worker_id
                       JOIN contractors c ON c.id = e.contractor_id
                       ORDER BY d.id DESC""")
    for dispute in disputes:
        dispute["worker_names"] = worker_names(dispute)
        dispute["contractor_names"] = localized_names(dispute["contractor_name"])
        del dispute["worker_aliases"]
    return {"contractors": contractors, "disputes": disputes}


REGISTER_COLUMNS = ("day", "site", "contractor", "worker", "wage", "advance", "deduction",
                    "paid_today", "status", "worker_reply", "sealed_at", "seal_hash")


def register() -> list[dict]:
    """Every wage line that was sent to a worker, oldest first, with its seal when it has one."""
    rows = db.q("""SELECT e.id, e.day, c.site, c.name AS contractor, w.name AS worker,
                          e.wage, e.advance, e.deduction, e.paid_today, e.status,
                          s.record, s.sealed_at, s.seal_hash
                   FROM entries e JOIN workers w ON w.id = e.worker_id
                   JOIN contractors c ON c.id = e.contractor_id
                   LEFT JOIN seals s ON s.entry_id = e.id
                   WHERE e.status != 'draft' ORDER BY e.day, e.id""")
    for row in rows:
        record = row.pop("record")
        if record:
            row["worker_reply"] = json.loads(record)["reply"]
        else:
            dispute = db.one("SELECT reply_transcript FROM disputes WHERE entry_id = ? "
                             "ORDER BY id DESC LIMIT 1", (row["id"],))
            row["worker_reply"] = dispute["reply_transcript"] if dispute else ""
    return rows


def escalate() -> int:
    """Send disputes the contractor has ignored up to the builder."""
    with db.transaction():
        return _escalate()


def _escalate() -> int:
    cutoff = db.iso(db.now() - timedelta(hours=setting("ESCALATION_HOURS", 48)))
    n = 0
    for d in db.q("SELECT * FROM disputes WHERE status = 'open' AND created_at <= ?", (cutoff,)):
        move(get_entry(d["entry_id"]), "escalated", "dispute not fixed in time")
        db.run("UPDATE disputes SET status = 'escalated' WHERE id = ?", (d["id"],))
        db.log(d["entry_id"], "notify_builder", "dispute escalated (logged only, no message sent)")
        n += 1
    return n
