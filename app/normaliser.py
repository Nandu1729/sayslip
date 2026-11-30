"""Turn spoken amounts into integers.

Handles English, Hindi and Telugu number words (romanised and native script),
digits in any script, and the Hindi fraction words that wages are quoted in:
saade (+1/2), sawa (+1/4), paune (-1/4), dedh (1.5) and dhai (2.5).

    "saade saat sau"      -> 750
    "aidu vandalu"        -> 500
    "डेढ़ हज़ार"            -> 1500
    "one thousand two hundred" -> 1200
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

# --- units: words worth 1..99 -------------------------------------------------

_HINDI_1_99 = (
    "ek do teen char paanch chhe saat aath nau das "
    "gyarah barah terah chaudah pandrah solah satrah atharah unnees bees "
    "ikkees baees teis chaubees pachchees chhabbees sattaees atthaees untees tees "
    "ikattees battees taintees chauntees paintees chhattees saintees adtees untaalees chaalees "
    "iktaalees bayaalees taintaalees chavaalees paintaalees chhiyaalees saintaalees adtaalees unchaas pachaas "
    "ikyaavan baavan tirepan chauvan pachpan chhappan sattaavan atthaavan unsath saath "
    "iksath baasath tirsath chaunsath painsath chhiyaasath sadsath adsath unhattar sattar "
    "ikhattar bahattar tihattar chauhattar pachhattar chhihattar sathattar athhattar unaasi assi "
    "ikyaasi bayaasi tiraasi chauraasi pachaasi chhiyaasi sataasi athaasi navaasi nabbe "
    "ikyaanve baanve tiraanve chauraanve pachaanve chhiyaanve sattaanve atthaanve ninyaanve"
).split()

UNITS: dict[str, float] = {w: i + 1 for i, w in enumerate(_HINDI_1_99)}

# Common alternative spellings people (and speech engines) actually produce.
UNITS.update({
    "aik": 1, "tin": 3, "chaar": 4, "panch": 5, "paach": 5, "che": 6, "chah": 6, "cheh": 6,
    "sat": 7, "aat": 8, "ath": 8, "nao": 9, "dus": 10, "gyara": 11, "bara": 12, "baarah": 12,
    "tera": 13, "chauda": 14, "pandra": 15, "sola": 16, "satra": 17, "athara": 18, "unnis": 19,
    "bis": 20, "pachis": 25, "pacchis": 25, "pachees": 25, "tis": 30, "chalis": 40, "chaalis": 40,
    "pachas": 50, "pachaas": 50, "sath": 60, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
    "pachattar": 75, "pachpan": 55, "paintalis": 45, "paintis": 35,
})
# "saath" must stay 60: "saat" is 7. Both are in the table above.

_EN = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
UNITS.update({w: i + 1 for i, w in enumerate(_EN)})
UNITS.update({"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50,
              "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90})

# Telugu, romanised. Drafts: a native speaker should confirm the spellings.
UNITS.update({
    "okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "mudu": 3, "nalugu": 4, "naalugu": 4,
    "aidu": 5, "ayidu": 5, "aaru": 6, "aru": 6, "edu": 7, "yedu": 7, "enimidi": 8,
    "tommidi": 9, "thommidi": 9, "padi": 10, "padakondu": 11, "pannendu": 12,
    "iravai": 20, "iravay": 20, "muppai": 30, "muppay": 30, "nalabhai": 40, "nalabai": 40,
    "yabhai": 50, "yabai": 50, "aravai": 60, "debbhai": 70, "debbai": 70,
    "enabhai": 80, "enabai": 80, "tombhai": 90, "tombai": 90,
})

# Devanagari
UNITS.update({
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "छे": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14,
    "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19,
    "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70,
    "पचहत्तर": 75, "अस्सी": 80, "नब्बे": 90,
})

# Telugu script
UNITS.update({
    "ఒకటి": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5, "ఆరు": 6,
    "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "ఇరవై": 20, "ముప్పై": 30, "ముప్ఫై": 30,
    "నలభై": 40, "యాభై": 50, "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80, "తొంభై": 90,
})

# Hindi words that are 1.5 and 2.5 on their own ("dedh sau" = 150).
UNITS.update({"dedh": 1.5, "derh": 1.5, "dhai": 2.5, "adhai": 2.5, "डेढ़": 1.5, "ढाई": 2.5})

# --- multipliers and fraction prefixes ---------------------------------------

HUNDRED = {"sau": 100, "hundred": 100, "hundreds": 100,
           "vanda": 100, "vandalu": 100, "vandala": 100, "nooru": 100, "nuru": 100,
           "सौ": 100, "వంద": 100, "వందలు": 100, "వందల": 100, "నూరు": 100}
THOUSAND = {"hazaar": 1000, "hazar": 1000, "hajar": 1000, "hajaar": 1000, "thousand": 1000,
            "veyyi": 1000, "veyi": 1000, "velu": 1000, "vela": 1000,
            "हज़ार": 1000, "हजार": 1000, "వెయ్యి": 1000, "వేలు": 1000, "వేల": 1000}
FRACTION = {"saade": 0.5, "sade": 0.5, "saadhe": 0.5, "sadhe": 0.5, "साढ़े": 0.5, "साढे": 0.5,
            "sawa": 0.25, "sava": 0.25, "सवा": 0.25,
            "paune": -0.25, "pauney": -0.25, "पौने": -0.25}

# Telugu fuses the digit into the hundred: ainooru = 500, ఐదొందలు = 500.
FUSED = {"innooru": 200, "rendonda": 200, "rendondalu": 200, "munnooru": 300, "moodondalu": 300,
         "nannooru": 400, "nalugondalu": 400, "ainooru": 500, "aidondalu": 500,
         "aarnooru": 600, "aarondalu": 600, "aaruvandalu": 600, "edondalu": 700, "ednooru": 700,
         "enimidondalu": 800, "tommidondalu": 900,
         "ఇన్నూరు": 200, "మున్నూరు": 300, "నన్నూరు": 400, "ఐనూరు": 500, "ఐదొందలు": 500,
         "ఆర్నూరు": 600, "ఆరొందలు": 600, "ఏడొందలు": 700, "ఎనిమిదొందలు": 800, "తొమ్మిదొందలు": 900}

_WORD_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|[\wऀ-ॿఀ-౿‌‍]+", re.UNICODE)


@dataclass
class Tok:
    """One token of a transcript. `value` is set when it is a number."""
    text: str
    value: int | None = None


def _clean(word: str) -> str:
    return unicodedata.normalize("NFC", word).lower().strip(".,;:!?/-–—₹'\"()")


def _digits(word: str) -> Decimal | None:
    w = word.replace(",", "")
    if re.fullmatch(r"\d+(\.\d+)?", w):
        return Decimal(w)  # also understands Devanagari and Telugu digits
    return None


def tokenize(text: str) -> list[Tok]:
    """Split a transcript into word and number tokens, merging spoken numbers.

    "Lakshmi ki saade saat sau" -> [Lakshmi, ki, 750]
    """
    words = [_clean(w) for w in _WORD_RE.findall(text or "")]
    words = [w for w in words if w]
    out: list[Tok] = []
    i = 0
    while i < len(words):
        value, used = _read_number(words, i)
        if used:
            out.append(Tok(" ".join(words[i:i + used]), value))
            i += used
        else:
            out.append(Tok(words[i]))
            i += 1
    return out


def _read_number(words: list[str], start: int) -> tuple[int | None, int]:
    """Read the longest number starting at `start`. Returns (value, words used)."""
    total = Decimal(0)    # completed thousands
    current = Decimal(0)  # the part being built
    frac = Decimal(0)     # pending saade/sawa/paune
    thousands_end = None
    i = start
    seen = False
    last_kind = ""
    had_hundred = False

    while i < len(words):
        w = words[i]
        d = _digits(w)
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if had_hundred and (d is not None or w in UNITS) and nxt in HUNDRED:
            break  # "paanch sau | saat sau" are two amounts, not one
        if d is not None:
            if seen and last_kind in ("digit", "unit") and frac == 0:
                break  # two separate numbers side by side ("600 100")
            if d >= 100 and seen and current and last_kind != "thousand":
                break
            current += d + frac
            frac = 0
            kind = "digit"
        elif w in FUSED:
            if seen and last_kind not in ("thousand",):
                break
            current += FUSED[w]
            had_hundred = True
            kind = "fused"
        elif w in FRACTION:
            if seen and last_kind not in ("thousand",):
                break
            frac = Decimal(FRACTION[w])
            kind = "frac"
        elif w in UNITS:
            if last_kind in ("unit", "digit") and frac == 0:
                # "twenty five" joins; "saat aath" (7, 8) does not.
                prev_is_tens = current % 10 == 0 and current >= 20
                if not (prev_is_tens and UNITS[w] < 10):
                    break
            current += Decimal(UNITS[w]) + frac
            frac = 0
            kind = "unit"
        elif w in HUNDRED:
            if had_hundred:
                break
            base = 1 if last_kind in ("", "frac", "thousand") else current
            current = (base + frac) * 100
            frac = 0
            had_hundred = True
            kind = "hundred"
        elif w in THOUSAND:
            if thousands_end is not None:
                # Start a new number after the first thousand, including its full prefix.
                i = thousands_end
                current = 0
                last_kind = "thousand"
                break
            base = 1 if last_kind in ("", "frac") else current
            total = (base + frac) * 1000
            current = 0
            frac = 0
            thousands_end = i + 1
            had_hundred = False
            kind = "thousand"
        elif w == "and" and seen and i + 1 < len(words) and (
                words[i + 1] in UNITS or _digits(words[i + 1]) is not None):
            i += 1
            continue
        else:
            break
        seen = True
        last_kind = kind
        i += 1

    if not seen or last_kind == "frac":
        return None, 0
    value = total + current
    if value != int(value):
        # Skip non-whole amounts as a unit so the multiplier cannot become a wage by itself.
        return None, i - start
    return int(value), i - start


def parse_amount(text: str) -> int | None:
    """The first amount in the text, or None."""
    for t in tokenize(text):
        if t.value is not None:
            return t.value
    return None


def find_amounts(text: str) -> list[int]:
    """Every amount in the text, in order."""
    return [t.value for t in tokenize(text) if t.value is not None]
