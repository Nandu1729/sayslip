"""Turn a contractor's spoken wage sentence into rows, one per worker.

Rule based on purpose: every amount in a row is a number that was actually
spoken, so nothing can be invented. A row is flagged, and cannot be sent,
when the worker is not recognised or the wage is missing or implausible.

    "Lakshmi ki 600, advance 100. Ramesh ko saat sau"
      -> Lakshmi: wage 600, advance 100
      -> Ramesh:  wage 700
"""
from __future__ import annotations

import re
from functools import lru_cache

from indic_transliteration import sanscript

from .names import clean_name, script_of, valid_name
from .normaliser import CURRENCY_WORDS, Tok, tokenize

KEYWORDS = {
    "wage": {"wage", "wages", "salary", "mazdoori", "majduri", "mazduri", "majdoori", "dihadi",
             "kooli", "kuli", "coolie", "मजदूरी", "मज़दूरी", "दिहाड़ी", "कूली", "कुली", "కూలీ", "కూలి"},
    "advance": {"advance", "advanced", "adwance", "peshgi", "एडवांस", "अडवांस", "पेशगी",
                "అడ్వాన్స్", "అడ్వాన్సు"},
    "deduction": {"deduction", "deduct", "deducted", "cut", "cutting", "kata", "kaat", "kaata",
                  "kate", "katauti", "kotha", "kota", "fine", "कटौती", "काटा", "काटे", "कटे", "काट",
                  "కోత", "కట్"},
    "paid_today": {"paid", "diya", "diye", "ichanu", "ichhanu", "icchanu", "ichesanu",
                   "cash", "दिया", "दिए", "दिये", "इच्चानों", "ఇచ్చాను", "ఇచ్చేశాను"},
}
_FIELD_OF = {w: field for field, words in KEYWORDS.items() for w in words}

# Verbs that come after their amount ("300 diya", "200 काटे"). They never reach forward.
_POSTFIX = {"diya", "diye", "दिया", "दिए", "दिये", "इच्चानों", "ichanu", "ichhanu", "icchanu", "ichesanu",
            "ఇచ్చాను", "ఇచ్చేశాను", "kata", "kaata", "kate", "काटा", "काटे", "कटे"}
_JOIN = {"and", "aur", "और", "మరియు", "inka"}
_BOTH = {"each", "both", "dono", "donon", "दोनों", "iddariki", "ఇద్దరికీ", "ఇద్దరికి", "sabko", "all"}
# Words that spread an advance or deduction over the workers already named:
# "Ramesh 700 Lakshmi 600 dono ko 100 advance".
_PAIR = {"both", "dono", "donon", "दोनों", "iddariki", "ఇద్దరికీ", "ఇద్దరికి"}
_EVERYONE = {"each", "sabko", "all", "सबको", "andariki", "అందరికీ", "అందరికి"}
_ADJUSTMENTS = ("advance", "deduction", "paid_today")
_NONE = {"no", "nahi", "nahin", "नहीं", "ledu", "లేదు", "without", "bina"}
_WAGE_LINK = {"is", "are", "was", "were", "है"}
_AMBIGUOUS_KOOLI = {"कोली", "कोहली"}

# Case endings stuck to a name: Lakshmiki, లక్ష్మికి, Rameshko.
_SUFFIXES = ("ki", "ku", "ko", "kee", "కి", "కు", "కీ", "కో", "ని", "को", "की", "कु")
_NAME_CUES = _JOIN | _BOTH | set(_SUFFIXES) | {
    "ka", "ke", "for", "gets", "got", "receives", "received", "earns", "को", "का", "की", "के", "s",
}
_NAME_FILLER = CURRENCY_WORDS | _NONE | _NAME_CUES | _WAGE_LINK | set(_FIELD_OF) | {
    "today", "worked", "half", "day", "days", "so", "has", "had", "will", "pay",
    "give", "gave", "to", "the", "worker", "of", "she", "he", "his", "her", "took", "from",
    "please", "then", "also", "after", "before", "a", "bit", "put", "just", "about", "only",
    "removed", "number", "usme", "mein", "mai", "me", "se", "de", "aaj", "hai", "tha", "din",
    "kuda", "eeroju", "ki", "उसे", "में", "से", "आज", "दिन", "केवल", "దీని", "కూడా", "ఈరోజు", "ఈ", "రోజు",
    "garu", "gaaru", "ji", "jee", "जी", "గారు",
}
# Honorifics a recognizer may join to the name: "Rameshji", "रमेशजी", "Lakshmigaru".
_HONORIFICS = ("gaaru", "garu", "ji", "jee", "जी", "గారు")

MIN_WAGE, MAX_WAGE = 100, 5000
OVERPAY_FLAG = "Advance, deduction and cash add up to more than the wage."


def adjustments_exceed_wage(row: dict) -> bool:
    return row["advance"] + row["deduction"] + row["paid_today"] > row["wage"]


def _match_worker(word: str, workers: list[dict]) -> dict | None:
    word = clean_name(word).casefold()
    candidates = [word]
    for s in _SUFFIXES:
        if word.endswith(s) and len(word) > len(s) + 2:
            candidates.append(word[: -len(s)])
    for honorific in _HONORIFICS:
        for candidate in list(candidates):
            if candidate.endswith(honorific) and len(candidate) > len(honorific) + 2:
                candidates.append(candidate[: -len(honorific)].strip())
    for name in candidates:
        eligible = [w for w in workers if name == word or not word.isascii() or w.get("lang") != "en"]
        direct = [w for w in eligible if clean_name(w["name"]).casefold() == name]
        if len(direct) == 1:
            return direct[0]
        matches = [w for w in eligible if name in w["aliases"]]
        if len(matches) == 1:
            return matches[0]
    return None


_SOUNDS = [("ksh", "ks"), ("x", "ks"), ("chh", "c"), ("ch", "c"), ("sh", "s"), ("th", "t"),
           ("dh", "d"), ("bh", "b"), ("kh", "k"), ("gh", "g"), ("ph", "f"), ("w", "v"), ("z", "j"),
           ("q", "k"), ("ck", "k"), ("ie", "i"), ("ee", "i"), ("ea", "i"), ("y", "i"), ("oo", "u"),
           ("e", "i"), ("o", "u")]


@lru_cache(maxsize=2048)
def sound_key(name: str) -> str:
    """A rough spelling-free key for how a name sounds, in any of the three scripts.

    "Laxmee", "Lakshmi", "लक्ष्मी" and "లక్ష్మి" share a key. Vowels are folded hard
    ("e" and "i", "o" and "u") because recognizers spell Indian names loosely.
    """
    name = clean_name(name).casefold()
    script = script_of(name)
    if script in ("hi", "te"):
        name = sanscript.transliterate(name, sanscript.DEVANAGARI if script == "hi" else sanscript.TELUGU,
                                       sanscript.ITRANS).casefold()
    name = re.sub(r"[^a-z]", "", name)
    for sound, simple in _SOUNDS:
        name = name.replace(sound, simple)
    name = re.sub(r"(.)\1+", r"\1", name)            # doubled letters: "imraan", "marry"
    name = re.sub(r"(?<=[^aiu])[au]$", "", name)       # a final short vowel: "Ramesha", "Rameshu"
    return name


def _near(a: str, b: str) -> bool:
    """True when two keys differ by at most one letter (insert, delete or change)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = j = edits = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            edits += 1
            if edits > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
            continue
        i += 1
        j += 1
    return edits + (len(b) - j) <= 1


def sounds_like_worker(word: str, workers: list[dict]) -> dict | None:
    """The one worker whose name sounds like `word`, for names a recognizer misspelled.

    A match found this way is never trusted alone: the row is flagged for the contractor
    to confirm. Short keys must match exactly, so ordinary words are not taken as names.
    """
    key = sound_key(word)
    if len(key) < 3:
        return None
    found = {}
    for worker in workers:
        for spelling in (worker["name"], *worker["aliases"]):
            other = sound_key(spelling)
            if other == key or (len(key) >= 5 and len(other) >= 5 and _near(key, other)):
                found[worker["id"]] = worker
    return next(iter(found.values())) if len(found) == 1 else None


def _initial(transcript: str, token: Tok) -> bool:
    return len(token.text) == 1 and transcript[token.end:token.end + 1] == "."


def _name_word(transcript: str, token: Tok) -> bool:
    return (token.value is None and valid_name(token.text)
            and (token.text not in _NAME_FILLER or _initial(transcript, token)))


def _candidate_name(raw: str) -> str:
    name = clean_name(raw)
    # Telugu case particles may be attached in a speech transcript. Keep
    # untreated spellings when the stem is ambiguous (for example జానకి).
    if name.endswith(("కి", "కు", "కీ")) and name[:-2].endswith(tuple("ాిీుూేైోౌం్") + ("్య", "్ర")):
        return name[:-2]
    return name


def _spoken_wage_marker(marker: Tok, first: Tok, second: Tok) -> bool:
    # These transcriptions can also be names. Require the surrounding wage phrase.
    return ((marker.text == "वागेश" and first.text in _WAGE_LINK and second.value is not None)
            or (marker.text in _AMBIGUOUS_KOOLI and first.value is not None
                and second.text in CURRENCY_WORDS))


def _worker_spans(transcript: str, toks: list[Tok], workers: list[dict], by_sound: bool = False):
    i = 0
    while i < len(toks):
        if not _name_word(transcript, toks[i]):
            i += 1
            continue
        j = i + 1
        while j < len(toks) and _name_word(transcript, toks[j]):
            gap = transcript[toks[j - 1].end:toks[j].start]
            allowed = " .\t" if _initial(transcript, toks[j - 1]) else " -'’\t"
            if gap.strip(allowed):
                break
            j += 1
        raw_name = clean_name(transcript[toks[i].start:toks[j - 1].end])
        name = _candidate_name(raw_name)
        known = _match_worker(raw_name, workers) or _match_worker(name, workers)
        if (not known and j - i > 1 and j + 1 < len(toks)
                and _spoken_wage_marker(toks[j - 1], toks[j], toks[j + 1])):
            stem = clean_name(transcript[toks[i].start:toks[j - 2].end])
            worker = _match_worker(stem, workers)
            if worker:
                if toks[j - 1].text == "वागेश":
                    toks[j - 1].text = "wages"
                yield i, j - 1, worker, stem
                i = j
                continue
        def has_cue(j):
            return (j < len(toks) and (
                toks[j].value is not None or toks[j].text in _NAME_CUES or toks[j].text in _FIELD_OF
            )) or (i >= 2 and toks[i - 1].text == "for" and toks[i - 2].value is not None)
        if not known and j - i > 1 and not has_cue(j):
            # A recognizer can run misheard words into a name: "EX Ramesh thought so".
            # A run like that would be dropped, losing the worker. A known worker's
            # name inside it starts that worker's row instead.
            inner = next((k for k in range(i, j)
                          if _match_worker(transcript[toks[k].start:toks[k].end], workers)), None)
            if inner is not None:
                i, j = inner, inner + 1
                raw_name = clean_name(transcript[toks[i].start:toks[i].end])
                name = _candidate_name(raw_name)
                known = _match_worker(raw_name, workers)
        cue = has_cue(j)
        if by_sound and not known and cue and valid_name(name):
            near = sounds_like_worker(raw_name, workers) or sounds_like_worker(name, workers)
            if near:
                known = {**near, "_by_sound": True}
        if known or (cue and valid_name(name)):
            yield i, j, known, name
        i = j


def _rows_from_segment(worker: dict | None, heard: str, toks: list[Tok]) -> dict | None:
    ambiguous_name = (len(toks) >= 3 and toks[0].text in _AMBIGUOUS_KOOLI
                      and _spoken_wage_marker(*toks[:3]))
    toks = [t for t in toks if t.text not in CURRENCY_WORDS]
    # Anything under 10 is a count ("ek din", "do"), not rupees.
    numbers = [i for i, t in enumerate(toks) if t.value is not None and t.value >= 10]
    if worker is None and not heard and not numbers:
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
        if (_FIELD_OF.get(t.text) == "wage" or (i == 0 and ambiguous_name)) and "wage" not in taken.values():
            pick = free_after(i) or free_before(i)[-1:]
            if pick:
                taken[pick[0]] = "wage"
    wage_named = "wage" in taken.values()
    missing_adjustment = False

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
        elif t.text not in _POSTFIX and not any(
                nearby.value == 0 for nearby in toks[max(0, i - 1):i + 2]):
            missing_adjustment = True

    for idx, field in taken.items():
        row[field] += toks[idx].value or 0

    free = [n for n in numbers if n not in taken]
    if free and not wage_named:
        row["wage"] = toks[free[0]].value or 0
        free = free[1:]
    if free:
        row["flag"] = "More than one amount heard. Check which one is the wage."

    if not row["wage"]:
        row["flag"] = "No wage heard for this worker."
    elif not MIN_WAGE <= row["wage"] <= MAX_WAGE:
        row["flag"] = f"₹{row['wage']} looks unusual for a day's wage. Check it."
    elif not row["flag"] and adjustments_exceed_wage(row):
        row["flag"] = OVERPAY_FLAG
    elif missing_adjustment and not row["flag"]:
        row["flag"] = "Check the amount for the advance, deduction or cash paid."
    if (worker is None or ambiguous_name or worker.get("_by_sound")) and not row["flag"]:
        row["flag"] = "Confirm the worker's name and wage."
    return row


def needs_amount_transcription(transcript: str) -> bool:
    toks = tokenize(transcript)
    return (not any(t.value is not None for t in toks)
            and any(t.text in CURRENCY_WORDS or t.text in KEYWORDS["wage"] for t in toks))


def extract_rows(transcript: str, workers: list[dict], by_sound: bool = False) -> list[dict]:
    """Rows for every worker named in the transcript, in spoken order.

    With `by_sound`, a name the recognizer misspelled is matched to the worker it sounds
    like, and the row is flagged for the contractor to confirm. Use it with a fixed roster.
    """
    toks = tokenize(transcript)
    segments: list[tuple[dict | None, str, list[Tok]]] = []
    owner: dict | None = None
    heard = ""
    cursor = 0
    for start, end, worker, name in _worker_spans(transcript, toks, workers, by_sound):
        if heard or start > cursor:
            segments.append((owner, heard, toks[cursor:start]))
        owner, heard, cursor = worker, name, end
    if heard or cursor < len(toks):
        segments.append((owner, heard, toks[cursor:]))

    # "advance 100 Lakshmi ko 600": words spoken before the first name belong to her.
    if len(segments) > 1 and not segments[0][1] and any(
            _FIELD_OF.get(t.text) or t.text == "for" for t in segments[0][2]):
        lead = segments.pop(0)[2]
        owner, heard, toks_ = segments[0]
        segments[0] = (owner, heard, lead + toks_)

    # "Lakshmi aur Ramesh dono ko 700": a name followed only by "and" shares the next amounts.
    for i in range(len(segments) - 2, -1, -1):
        worker, name, seg = segments[i]
        nxt = segments[i + 1][2]
        has_number = any(t.value is not None and t.value >= 10 for t in seg)
        joined = any(t.text in _JOIN for t in seg) or any(t.text in _BOTH for t in nxt)
        if name and not has_number and joined and len(seg) <= 3:
            segments[i] = (worker, name, nxt)

    rows = []
    for worker, name, seg in segments:
        row = _rows_from_segment(worker, name, seg)
        if not row:
            continue
        _share_adjustments(row, seg, rows)
        rows.append(row)
    return rows


def _share_adjustments(row: dict, seg: list[Tok], earlier: list[dict]) -> None:
    """Copy an adjustment said for "both" or "all" onto the workers named before it."""
    amounts = [i for i, t in enumerate(seg) if t.value is not None and t.value >= 10]
    spread = [(i, t.text) for i, t in enumerate(seg) if t.text in _PAIR | _EVERYONE]
    # The word must come after this worker's own wage, or the amounts were already shared.
    if not (earlier and spread and amounts and spread[0][0] > amounts[0]) or row["flag"]:
        return
    targets = earlier[-1:] if spread[0][1] in _PAIR else earlier
    for other in targets:
        for field in _ADJUSTMENTS:
            if row[field] and not other[field]:
                other[field] = row[field]
        total = sum(other[f] for f in _ADJUSTMENTS)
        if total > other["wage"] and not other["flag"]:
            other["flag"] = "Advance, deduction and cash add up to more than the wage."
