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

_HINDI_NATIVE = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस "
    "ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस "
    "इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस "
    "इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
    "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ "
    "इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर "
    "इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी "
    "इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी अट्ठासी नवासी नब्बे "
    "इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()
UNITS.update({unicodedata.normalize("NFC", word): n for n, word in enumerate(_HINDI_NATIVE)})

# Common alternative spellings people (and speech engines) actually produce.
UNITS.update({
    "aik": 1, "tin": 3, "chaar": 4, "panch": 5, "paach": 5, "che": 6, "chah": 6, "cheh": 6, "chhah": 6,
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

# Mixed speech can be transcribed phonetically in the script used for a name.
UNITS.update({
    "वन": 1, "टू": 2, "थ्री": 3, "फोर": 4, "फ़ोर": 4, "फाइव": 5, "फ़ाइव": 5,
    "सिक्स": 6, "सेवन": 7, "एट": 8, "एइट": 8, "नाइन": 9,
    "టూ": 2, "త్రీ": 3, "ఫోర్": 4, "ఫైవ్": 5, "సిక్స్": 6, "సెవెన్": 7,
    "ఎయిట్": 8, "నైన్": 9, "వన్": 1,
    "फिफ्टी": 50, "फ़िफ़्टी": 50, "ఫిఫ్టీ": 50, "fives": 5,
})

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

_TELUGU_NATIVE = (
    "సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది "
    "పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పందొమ్మిది"
).split()
_TELUGU_TENS = "ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై".split()
UNITS.update({word: n for n, word in enumerate(_TELUGU_NATIVE)})
UNITS.update({word: n * 10 for n, word in enumerate(_TELUGU_TENS, 2)})
UNITS.update({"ఒక": 1, "అయిదు": 5, "పదనాలుగు": 14,
              "పదెనిమిది": 18, "పంతొమ్మిది": 19, "ముప్ఫై": 30,
              "padnalugu": 14, "padihenu": 15, "padaharu": 16,
              "padihedu": 17, "paddenimidi": 18, "pandommidi": 19, "zero": 0})

# Fractional number words before a scale, as in "dedh sau" and "రెండున్నర వేలు".
UNITS.update({"dedh": 1.5, "derh": 1.5, "dhai": 2.5, "adhai": 2.5, "डेढ़": 1.5, "ढाई": 2.5,
              "ఒకటిన్నర": 1.5, "రెండున్నర": 2.5, "మూడున్నర": 3.5, "నాలుగున్నర": 4.5,
              "okatinara": 1.5, "rendunnara": 2.5, "moodunnara": 3.5})

# --- multipliers and fraction prefixes ---------------------------------------

HUNDRED = {"sau": 100, "hundred": 100, "hundreds": 100,
           "vanda": 100, "vandalu": 100, "vandala": 100, "nooru": 100, "nuru": 100,
           "सौ": 100, "हंड्रेड": 100, "हन्ड्रेड": 100, "हण्ड्रेड": 100,
           "వంద": 100, "వందలు": 100, "వందల": 100, "నూరు": 100, "హండ్రెడ్": 100}
CURRENCY_WORDS = {"rupees", "rupee", "rupeee", "rupaye", "rupay", "rupaya", "rupiya", "rupayalu", "rupayala", "rs",
                  "रुपये", "रूपये", "रुपए", "रुपया", "रुपय", "रूपयालू", "రూపాయలు", "రూపాయల", "రూపాయి"}
_TELUGU_HUNDRED_IN_HINDI = {"वन्द", "वंद", "वन्दल", "वंदल"}
_TELUGU_RUPEES_IN_HINDI = {"रूपयालू", "रूपयालु", "रुपयालू", "रुपयालु", "उपयालू", "रूपये", "रुपये"}
# Code-mixed dictation can write Telugu units and "vandalu" in another script.
# These ambiguous spellings are only numbers when the unit and scale occur together.
_TELUGU_UNITS_IN_HINDI = {
    "ऒग": "ఒక", "रेंडू": "రెండు", "आरु": "ఆరు", "आरू": "ఆరు",
    "एडु": "ఏడు", "एडू": "ఏడు", "एड़ु": "ఏడు",
}
_TELUGU_TRANSCRIBED_HUNDREDS = _TELUGU_HUNDRED_IN_HINDI | {
    "वंदा", "वंदलू", "बंदलू", "बंदलु", "बंदलों", "బందలు",
}
THOUSAND = {"hazaar": 1000, "hazar": 1000, "hajar": 1000, "hajaar": 1000, "thousand": 1000,
            "veyyi": 1000, "veyi": 1000, "velu": 1000, "vela": 1000,
            "हज़ार": 1000, "हजार": 1000, "थाउज़ंड": 1000, "थाउजंड": 1000,
            "వెయ్యి": 1000, "వేలు": 1000, "వేల": 1000, "థౌజండ్": 1000, "థౌసండ్": 1000}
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

_TELUGU_JOINED = {
    start + end: (start, end)
    for start in (*_TELUGU_NATIVE[2:10], "ఒక", "అయిదు")
    for end in ("వంద", "వందలు", "వందల", "వెయ్యి", "వేలు", "వేల")
}
_TELUGU_JOINED.update({
    tens + unit: (tens, unit)
    for tens in _TELUGU_TENS for unit in _TELUGU_NATIVE[1:10]
})
_TELUGU_JOINED.update({"వెయ్యిన్నర": ("ఒకటిన్నర", "వెయ్యి"), "veyyinnara": ("okatinara", "veyyi"),
                      "ఏక్సౌ": ("ek", "sau")})
for word, value in tuple(FUSED.items()):
    if word.endswith("దలు"):
        FUSED[word[:-1]] = value  # ఐదొందల యాభై

_WORD_RE = re.compile(r"\d+(?:(?:,\d{3})+|(?:,\d{2})+,\d{3})?(?:\.\d+)?|[\wऀ-ॿఀ-౿‌‍]+", re.UNICODE)
_NUMBER_BREAK = re.compile(r"[.,;!?।॥]")


@dataclass
class Tok:
    """One token of a transcript. `value` is set when it is a number."""
    text: str
    value: int | None = None
    start: int = 0
    end: int = 0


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
    text = text or ""
    separated = text.translate(str.maketrans({"।": " ", "॥": " "}))
    words = []
    positions = []
    breaks: set[int] = set()
    for match in _WORD_RE.finditer(separated):
        word = _clean(match[0].replace("\u200c", "").replace("\u200d", ""))
        if word:
            if positions and _NUMBER_BREAK.search(text[positions[-1][1]:match.start()]):
                breaks.add(len(words))
            parts = _TELUGU_JOINED.get(word, (word,))
            words.extend(parts)
            positions.extend([match.span()] * len(parts))
    for i, following in enumerate(words[1:]):
        if i + 1 in breaks:
            continue
        if words[i] in {"savv", "సౌ"} and following in CURRENCY_WORDS:
            words[i] = "sau"
        elif following in _TELUGU_TRANSCRIBED_HUNDREDS:
            unit = _TELUGU_UNITS_IN_HINDI.get(words[i].removeprefix("कु"), words[i])
            if unit in _TELUGU_NATIVE[1:10] or unit in ("ఒక", "అయిదు"):
                words[i:i + 2] = [unit, "వందలు"]
                if i + 2 < len(words) and i + 2 not in breaks and words[i + 2] == "याभी":
                    words[i + 2] = "యాభై"
    out: list[Tok] = []
    i = 0
    while i < len(words):
        value, used = _read_number(words, i, breaks)
        if used:
            out.append(Tok(" ".join(words[i:i + used]), value, positions[i][0], positions[i + used - 1][1]))
            i += used
        else:
            out.append(Tok(words[i], start=positions[i][0], end=positions[i][1]))
            i += 1
    return out


_ENGLISH_ONES = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
_ENGLISH_TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"}


def _read_number(words: list[str], start: int, breaks: set[int]) -> tuple[int | None, int]:
    """Read the longest number starting at `start`. Returns (value, words used)."""
    total = Decimal(0)    # completed thousands
    current = Decimal(0)  # the part being built
    frac = Decimal(0)     # pending saade/sawa/paune
    thousands_tail: tuple[int, Decimal] | None = None
    i = start
    seen = False
    last_kind = ""
    had_hundred = False

    while i < len(words) and (i == start or i not in breaks):
        w = words[i]
        d = _digits(w)
        nxt = words[i + 1] if i + 1 < len(words) and i + 1 not in breaks else ""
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
                previous_word = words[i - 2] if words[i - 1] == "and" else words[i - 1]
                previous = _digits(previous_word) if last_kind == "digit" else UNITS[previous_word]
                prev_is_tens = previous is not None and 20 <= previous < 100 and previous % 10 == 0
                if (last_kind == "unit" and previous_word in _ENGLISH_ONES and w in _ENGLISH_TENS
                        and current == previous and total == 0):
                    current = Decimal(previous * 100)   # "five fifty" is 550
                    had_hundred = True
                elif not (prev_is_tens and UNITS[w] < 10):
                    break
            current += Decimal(UNITS[w]) + frac
            frac = 0
            kind = "unit"
        elif w in HUNDRED or (w in _TELUGU_HUNDRED_IN_HINDI and nxt in _TELUGU_RUPEES_IN_HINDI):
            if had_hundred:
                break
            base = 1 if last_kind in ("", "frac", "thousand") else current
            current = (base + frac) * 100
            frac = 0
            had_hundred = True
            kind = "hundred"
        elif w in THOUSAND:
            if thousands_tail is not None:
                # Keep any completed hundreds with the first amount.
                i, current = thousands_tail
                last_kind = "thousand"
                break
            base = 1 if last_kind in ("", "frac") else current
            total = (base + frac) * 1000
            current = 0
            frac = 0
            had_hundred = False
            kind = "thousand"
        elif w == "and" and seen and (nxt in UNITS or _digits(nxt) is not None):
            i += 1
            continue
        else:
            break
        seen = True
        last_kind = kind
        i += 1
        if kind == "thousand" or (thousands_tail is not None and kind in ("hundred", "fused")):
            thousands_tail = (i, current)

    if last_kind == "frac" and thousands_tail is not None:
        i, current = thousands_tail
        last_kind = "thousand"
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


def spoken_amount(amount: int, lang: str) -> str:
    """Spell out Indic amounts for speech engines that misread numeric digits."""
    if lang not in ("hi", "te"):
        return str(amount)
    if amount < 0:
        prefix = "ऋण" if lang == "hi" else "మైనస్"
        return f"{prefix} {spoken_amount(-amount, lang)}"
    if amount < 100:
        if lang == "hi":
            return _HINDI_NATIVE[amount]
        if amount < 20:
            return _TELUGU_NATIVE[amount]
        tens, unit = divmod(amount, 10)
        return " ".join(filter(None, (_TELUGU_TENS[tens - 2], _TELUGU_NATIVE[unit] if unit else "")))

    scales = ((10_000_000, "करोड़", "కోటి", "కోట్లు"), (100_000, "लाख", "లక్ష", "లక్షలు"),
              (1000, "हज़ार", "వెయ్యి", "వేలు"), (100, "सौ", "వంద", "వందలు"))
    for scale, hindi, singular, plural in scales:
        if amount >= scale:
            count, rest = divmod(amount, scale)
            label = hindi if lang == "hi" else singular if count == 1 else plural
            prefix = label if lang == "te" and count == 1 else f"{spoken_amount(count, lang)} {label}"
            return f"{prefix} {spoken_amount(rest, lang)}" if rest else prefix
    raise AssertionError("Missing amount scale")
