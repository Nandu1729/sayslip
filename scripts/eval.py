"""Measure the pipeline on the sample cases and write docs/eval.md.

    python scripts/eval.py          # exit code 1 if a pass mark is missed

Every number in the report is computed by this run. Cases are text transcripts
(what a speech engine returns), so this measures understanding, not hearing.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DATABASE_PATH"] = ":memory:"

from app import db, service  # noqa: E402
from app.extraction import extract_rows  # noqa: E402
from app.intents import classify  # noqa: E402

FIELDS = ("wage", "advance", "deduction", "paid_today")


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (ROOT / "samples" / name).read_text("utf8").splitlines() if line.strip()]


def main() -> int:
    seed = Path(__file__).resolve().parent.parent / "samples" / "workers.json"
    for worker_id, name, lang, aliases in json.loads(seed.read_text(encoding="utf-8")):
        db.run("INSERT OR IGNORE INTO workers (id,name,lang,aliases) VALUES (?,?,?,?)",
               (worker_id, name, lang, json.dumps(aliases, ensure_ascii=False)))
    workers = db.workers()
    failures: list[str] = []

    # 1. Extraction: every expected row must come out exactly, with no extras.
    cases = load("extraction.jsonl")
    rows_total = rows_ok = sentences_ok = 0
    for case in cases:
        got = [[r["worker_name"], *(r[f] for f in FIELDS)] for r in extract_rows(case["text"], workers)]
        expected_rows = Counter(map(tuple, case["rows"]))
        extracted_rows = Counter(map(tuple, got))
        good = (expected_rows & extracted_rows).total()
        rows_total += len(case["rows"])
        rows_ok += good
        if got == case["rows"]:
            sentences_ok += 1
        else:
            failures.append(f"extraction: {case['text']!r}\n    expected {case['rows']}\n    got      {got}")

    # 1b. Held-out sentences: written after tuning and never used to change the rules.
    held = load("holdout.jsonl")
    held_ok = 0
    for case in held:
        got = [[r["worker_name"], *(r[f] for f in FIELDS)] for r in extract_rows(case["text"], workers)]
        if got == case["rows"]:
            held_ok += 1
        else:
            failures.append(f"held-out: {case['text']!r}\n    expected {case['rows']}\n    got      {got}")

    # 2. Reply intents.
    replies = load("replies.jsonl")
    intents_ok = 0
    for r in replies:
        kind = classify(r["text"], r["wage"]).kind
        if kind == r["intent"]:
            intents_ok += 1
        else:
            failures.append(f"intent: {r['text']!r} expected {r['intent']} got {kind}")

    # 3. False seals: run each reply through the real conversation.
    false_seals = missed_seals = 0
    for r in replies:
        db.reset()
        entry = service.send([service.capture("Lakshmi ki 600", 1)[0]["id"]])[0]
        service.reply(entry["token"], "haan")
        service.reply(entry["token"], r["text"])
        sealed = service.get_entry(entry["id"])["status"] == "confirmed"
        if sealed and r["intent"] != "yes":
            false_seals += 1
            failures.append(f"FALSE SEAL: {r['text']!r}")
        if not sealed and r["intent"] == "yes":
            missed_seals += 1

    # 4. Speed of the full capture step.
    times = []
    for case in cases[:20]:
        db.reset()
        start = time.perf_counter()
        service.capture(case["text"], 1)
        times.append((time.perf_counter() - start) * 1000)

    pct = lambda a, b: f"{a}/{b} ({100 * a / b:.0f}%)"
    results = [
        ("Wage sentences fully correct", len(cases), "at least 90%", pct(sentences_ok, len(cases)), sentences_ok / len(cases) >= 0.9),
        ("Wage rows with every amount correct", rows_total, "at least 95%", pct(rows_ok, rows_total), rows_ok / rows_total >= 0.95),
        ("Held-out wage sentences fully correct (not used for tuning)", len(held), "at least 80%", pct(held_ok, len(held)), held_ok / len(held) >= 0.8),
        ("Worker replies classified correctly", len(replies), "at least 95%", pct(intents_ok, len(replies)), intents_ok / len(replies) >= 0.95),
        ("False seals (sealed without a clear yes)", len(replies), "exactly 0", str(false_seals), false_seals == 0),
        ("Clear yes that failed to seal", sum(r["intent"] == "yes" for r in replies), "exactly 0", str(missed_seals), missed_seals == 0),
        ("Median time to turn a sentence into saved rows", len(times), "under 50 ms", f"{statistics.median(times):.1f} ms", statistics.median(times) < 50),
    ]

    out = ["# Evaluation results", "",
           f"Written by `python scripts/eval.py` on {date.today().isoformat()}. Every number below was computed in that run.", "",
           "Engine: rule-based parser and intent rules, no language model, no network. Inputs are text transcripts of the kind a speech engine returns (Latin, Devanagari and Telugu script), so this measures understanding, not speech recognition accuracy. Recognition accuracy with real voices has not been measured yet. The parser rules were tuned on the first 30 wage sentences, so those scores are a regression check. The held-out row is the honest estimate for sentences the rules have not seen.", "",
           "| Test | Cases | Pass mark | Result | Pass |", "|---|---|---|---|---|"]
    out += [f"| {n} | {size} | {mark} | {res} | {'yes' if ok else 'NO'} |" for n, size, mark, res, ok in results]
    out += ["", "## Cases that did not match", ""]
    out += [f"```\n{f}\n```" for f in failures] or ["None."]
    (ROOT / "docs" / "eval.md").write_text("\n".join(out) + "\n", "utf8")

    for n, _, mark, res, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {n}: {res}  (need {mark})")
    for f in failures:
        print("  -", f)
    return 0 if all(r[4] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
