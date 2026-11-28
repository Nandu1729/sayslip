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
    "wage": {"wage", "wages", "salary", "mazdoori", "majduri", "mazduri", "majdoori", "dihadi",
             "kooli", "kuli", "coolie", "मजदूरी", "मज़दूरी", "दिहाड़ी", "కూలీ", "కూలి"},
    "advance": {"advance", "advanced", "adwance", "peshgi", "एडवांस", "अडवांस", "पेशगी",
                "అడ్వాన్స్", "అడ్వాన్సు"},
    "deduction": {"deduction", "deduct", "deducted", "cut", "cutting", "kata", "kaat", "kaata",
                  "kate", "katauti", "kotha", "kota", "fine", "कटौती", "काटा", "काटे", "कटे", "काट",
                  "కోత", "కట్"},
    "paid_today": {"paid", "diya", "diye", "ichanu", "ichhanu", "icchanu", "ichesanu",
                   "cash", "दिया", "दिए", "दिये", "ఇచ్చాను", "ఇచ్చేశాను"},
}
_FIELD_OF = {w: field for field, words in KEYWORDS.items() for w in words}

# Verbs that come after their amount ("300 diya", "200 काटे"). They never reach forward.
_POSTFIX = {"diya", "diye", "दिया", "दिए", "दिये", "ichanu", "ichhanu", "icchanu", "ichesanu",
            "ఇచ్చాను", "ఇచ్చేశాను", "kata", "kaata", "kate", "काटा", "काटे", "कटे"}
# Currency words carry no meaning here and get in the way of "200 rupaye advance".
_CURRENCY = {"rupees", "rupee", "rupaye", "rupay", "rupaya", "rupiya", "rupayalu", "rupayala", "rs",
             "रुपये", "रुपए", "रुपया", "रुपय", "రూపాయలు", "రూపాయల", "రూపాయి"}
_JOIN = {"and", "aur", "और", "మరియు", "inka"}
_BOTH = {"each", "both", "dono", "donon", "दोनों", "iddariki", "ఇద్దరికీ", "ఇద్దరికి", "sabko", "all"}
_NONE = {"no", "nahi", "nahin", "नहीं", "ledu", "లేదు", "without", "bina"}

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
    toks = [t for t in toks if t.text not in _CURRENCY]
    # Anything under 10 is a count ("ek din", "do"), not rupees.
    numbers = [i for i, t in enumerate(toks) if t.value is not None and t.value >= 10]
    if worker is None and not numbers:
        return None
    row = {"worker_id": worker["id"] if worker else None,
           "worker_name": worker["name"] if worker else heard,
           "wage": 0, "advance": 0, "deduction": 0, "paid_today": 0, "flag": ""}
    taken: dict[int, str] = {}

    def free_after(i: int) -> list[int]:
        return [n for n in numbers if i < n <= i + 3 and n not in taken]

    def free_before(i: int) -> list[int]:
        return [n for n in numbers if n < i and n not in taken]

    # 1. An explicit wage word ("mazdoori 700", "kooli 600") settles which number is the wage.
    for i, t in enumerate(toks):
        if _FIELD_OF.get(t.text) == "wage" and "wage" not in taken.values():
            pick = free_after(i) or free_before(i)[-1:]
            if pick:
                taken[pick[0]] = "wage"
    wage_named = "wage" in taken.values()

    # 2. Advance, deduction and cash-paid words claim a number near them.
    for i, t in enumerate(toks):
        field = _FIELD_OF.get(t.text)
        if not field or field == "wage":
            continue
        if i + 1 < len(toks) and toks[i + 1].text in _NONE or (i and toks[i - 1].text in _NONE):
            continue                                   # "no advance"
        before, after = free_before(i), free_after(i)
        # The first number is presumed to be the wage unless a wage word said otherwise.
        usable_before = [n for n in before if wage_named or n != numbers[0]]
        gap = toks[usable_before[-1] + 1:i] if usable_before else []
        adjacent = usable_before and len(gap) <= 1 and not any(
            g.value is not None or g.text in _FIELD_OF for g in gap)
        prev = toks[i - 1] if i else None
        if adjacent:
            pick = usable_before[-1]                   # "200 advance", "300 de diya"
        elif t.text in _POSTFIX:
            # A verb right after a keyword ("advance kata") or after the wage itself
            # ("800 diye") adds nothing. After someone else's number it starts a new
            # amount: "advance 150 kata 50".
            follows_claimed_number = prev is not None and (i - 1) in taken
            pick = after[0] if after and follows_claimed_number else None
        elif after:
            pick = after[0]                            # "advance 200"
        else:
            pick = usable_before[-1] if usable_before else None
        if pick is not None:
            taken[pick] = field

    for idx, field in taken.items():
        row[field] += toks[idx].value or 0

    free = [n for n in numbers if n not in taken]
    if free and not wage_named:
        row["wage"] = toks[free[0]].value or 0
        free = free[1:]
    if free:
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

    # "advance 100 Lakshmi ko 600": words spoken before the first name belong to her.
    if len(segments) > 1 and segments[0][0] is None and any(
            _FIELD_OF.get(t.text) for t in segments[0][2]):
        lead = segments.pop(0)[2]
        owner, heard, toks_ = segments[0]
        segments[0] = (owner, heard, lead + toks_)

    # "Lakshmi aur Ramesh dono ko 700": a name followed only by "and" shares the next amounts.
    for i in range(len(segments) - 2, -1, -1):
        worker, name, seg = segments[i]
        nxt = segments[i + 1][2]
        has_number = any(t.value is not None and t.value >= 10 for t in seg)
        joined = any(t.text in _JOIN for t in seg) or any(t.text in _BOTH for t in nxt)
        if worker and not has_number and joined and len(seg) <= 3:
            segments[i] = (worker, name, nxt)

    rows = []
    for worker, name, seg in segments:
        row = _rows_from_segment(worker, name or "?", seg)
        if row:
            rows.append(row)
    return rows
