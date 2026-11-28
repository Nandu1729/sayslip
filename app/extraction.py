"""Turn a contractor's spoken wage sentence into rows, one per worker.

Rule based on purpose: every amount in a row is a number that was actually
spoken, so nothing can be invented. A row is flagged, and cannot be sent,
when the worker is not recognised or the wage is missing or implausible.

    "Lakshmi ki 600, advance 100. Ramesh ko saat sau"
      -> Lakshmi: wage 600, advance 100
      -> Ramesh:  wage 700
"""
from __future__ import annotations

import difflib

from .normaliser import Tok, tokenize

KEYWORDS = {
    "advance": {"advance", "advanced", "adwance", "peshgi", "एडवांस", "अडवांस", "पेशगी",
                "అడ్వాన్స్", "అడ్వాన్సు", "ముందు"},
    "deduction": {"deduction", "deduct", "cut", "cutting", "kata", "kaat", "kaata", "katauti",
                  "kotha", "kota", "fine", "कटौती", "काटा", "काट", "కోత", "కట్"},
    "paid_today": {"paid", "diya", "diye", "de", "ichanu", "ichhanu", "icchanu", "ichesanu",
                   "cash", "दिया", "दिए", "ఇచ్చాను", "ఇచ్చేశాను"},
}
_FIELD_OF = {w: field for field, words in KEYWORDS.items() for w in words}

# Case endings stuck to a name: Lakshmiki, లక్ష్మికి, Rameshko.
_SUFFIXES = ("ki", "ku", "ko", "kee", "కి", "కు", "కీ", "ని", "को")

MIN_WAGE, MAX_WAGE = 100, 5000


def _match_worker(word: str, workers: list[dict]) -> dict | None:
    candidates = [word]
    for s in _SUFFIXES:
        if word.endswith(s) and len(word) > len(s) + 2:
            candidates.append(word[: -len(s)])
    best, best_score = None, 0.0
    for w in workers:
        for alias in w["aliases"]:
            for c in candidates:
                if c == alias:
                    return w
                if len(c) >= 4 and c.isascii() and alias.isascii():
                    score = difflib.SequenceMatcher(None, c, alias).ratio()
                    if score > best_score:
                        best, best_score = w, score
    return best if best_score >= 0.82 else None


def _rows_from_segment(worker: dict | None, heard: str, toks: list[Tok]) -> dict | None:
    # Anything under 10 is a count ("ek din", "do"), not rupees.
    numbers = [i for i, t in enumerate(toks) if t.value is not None and t.value >= 10]
    if worker is None and not numbers:
        return None
    row = {"worker_id": worker["id"] if worker else None,
           "worker_name": worker["name"] if worker else heard,
           "wage": 0, "advance": 0, "deduction": 0, "paid_today": 0, "flag": ""}
    taken: dict[int, str] = {}

    # A keyword claims the number right before it (unless that is the wage),
    # else the next number within 3 tokens, else the previous one.
    for i, t in enumerate(toks):
        field = _FIELD_OF.get(t.text)
        if not field:
            continue
        after = [n for n in numbers if i < n <= i + 3 and n not in taken]
        before = [n for n in numbers if n < i and n not in taken]
        if before and before[-1] == i - 1 and before[-1] != numbers[0]:
            pick = before[-1]          # "200 advance": the number right before it
        else:
            pick = after[0] if after else (before[-1] if before else None)
        # Never let a keyword steal the only number: that one is the wage.
        if pick is not None and (len(numbers) - len(taken) > 1 or after):
            taken[pick] = field
    for idx, field in taken.items():
        row[field] += toks[idx].value or 0

    free = [n for n in numbers if n not in taken]
    if free:
        row["wage"] = toks[free[0]].value or 0
        if len(free) > 1:
            row["flag"] = "More than one amount heard. Check which one is the wage."

    if worker is None:
        row["flag"] = "Name not recognised. Pick the worker."
    elif not row["wage"]:
        row["flag"] = "No wage heard for this worker."
    elif not MIN_WAGE <= row["wage"] <= MAX_WAGE:
        row["flag"] = f"₹{row['wage']} looks unusual for a day's wage. Check it."
    elif row["advance"] + row["deduction"] + row["paid_today"] > row["wage"] and not row["flag"]:
        row["flag"] = "Advance, deduction and cash add up to more than the wage."
    return row


def extract_rows(transcript: str, workers: list[dict]) -> list[dict]:
    """Rows for every worker named in the transcript, in spoken order."""
    toks = tokenize(transcript)
    segments: list[tuple[dict | None, str, list[Tok]]] = []
    current: list[Tok] = []
    owner: dict | None = None
    heard = ""
    for t in toks:
        w = _match_worker(t.text, workers) if t.value is None else None
        if w:
            if owner or current:
                segments.append((owner, heard, current))
            owner, heard, current = w, t.text, []
        else:
            current.append(t)
    if owner or current:
        segments.append((owner, heard, current))

    rows = []
    for worker, name, seg in segments:
        row = _rows_from_segment(worker, name or "?", seg)
        if row:
            rows.append(row)
    return rows
