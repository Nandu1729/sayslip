"""Preserve names as entered while displaying them in the chosen script."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from indic_transliteration import sanscript

SCRIPTS = {"hi": sanscript.DEVANAGARI, "te": sanscript.TELUGU}
_NAME_PARTS = re.compile(r"[^\W\d_]+(?:[\u0900-\u097f\u0c00-\u0c7f]*)", re.UNICODE)
_PRONUNCIATIONS = {"mary": "merii", "kavya": "kaavya", "raju": "raajuu", "mestri": "mestrii", "thekedar": "Thekedaar"}


def clean_name(value: str) -> str:
    value = value.replace("\u200c", "").replace("\u200d", "")
    return " ".join(unicodedata.normalize("NFC", value).split())


def valid_name(value: str) -> bool:
    return (
        0 < len(value) <= 120
        and any(char.isalpha() for char in value)
        and all(
            unicodedata.category(char)[0] in "LM" or char in " .-'’"
            for char in value
        )
    )


def script_of(value: str) -> str:
    for char in value:
        if 0x0900 <= ord(char) <= 0x097F:
            return "hi"
        if 0x0C00 <= ord(char) <= 0x0C7F:
            return "te"
        if char.isascii() and char.isalpha():
            return "en"
    return "en"


def _roman_to_indic(part: str, lang: str) -> str:
    spelling = "".join(char for char in unicodedata.normalize("NFKD", part.lower())
                       if not unicodedata.combining(char))
    spelling = _PRONUNCIATIONS.get(spelling, spelling)
    # Common English / Indian spellings for sounds in the transliteration scheme.
    spelling = re.sub(r"ck|qu|x|ph|ee|oo|[zc]", lambda m: {
        "ck": "k", "qu": "kv", "x": "ks", "ph": "f", "ee": "ii", "oo": "uu",
        "z": "z", "c": "k",
    }[m[0]], spelling)
    spelling = re.sub(r"(?<=[bcdfghjklmnpqrstvwxz])y$", "ii", spelling)
    spelling = re.sub(r"(?<!i)i$", "ii", spelling)
    spelling = re.sub(r"umar$", "umaar", spelling)
    rendered = sanscript.transliterate(spelling, sanscript.ITRANS, SCRIPTS[lang])
    # Hindi readers naturally suppress a final inherent vowel on names.
    return rendered.removesuffix("्") if lang == "hi" else rendered


def _convert(part: str, lang: str) -> str:
    source = script_of(part)
    if source == lang:
        return part
    if source == "en":
        return _roman_to_indic(part, lang)
    if lang != "en":
        return sanscript.transliterate(part, SCRIPTS[source], SCRIPTS[lang])
    roman = sanscript.transliterate(part, SCRIPTS[source], sanscript.IAST)
    final_schwa = source == "hi" and roman.endswith("a") and len(roman) > 2
    if final_schwa:
        roman = roman[:-1]
    roman = roman.replace("ś", "sh").replace("ṣ", "sh").replace("ī", "ee")
    ascii_name = "".join(char for char in unicodedata.normalize("NFKD", roman)
                         if not unicodedata.combining(char))
    return ascii_name.capitalize()


@lru_cache(maxsize=1024)
def localized_name(value: str, lang: str, aliases: tuple[str, ...] = ()) -> str:
    if lang not in ("hi", "te", "en"):
        return value
    if script_of(value) == lang and not any(script_of(part) != lang for part in value.split()):
        return value
    preferred = next((alias for alias in aliases if script_of(alias) == lang), "")
    if preferred:
        return preferred.title() if lang == "en" else preferred
    return _NAME_PARTS.sub(lambda match: _convert(match[0], lang), value)


def localized_names(value: str | None, aliases: tuple[str, ...] = ()) -> dict[str, str]:
    return {lang: localized_name(value or "", lang, aliases) for lang in ("en", "hi", "te")}
