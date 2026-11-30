"""Classify what a worker said back.

The order of checks is the safety rule of the product: anything that is not a
clear yes must never seal a wage line. Mixed signals, silence and noise all
come out as "unclear" or "silence".
"""
from __future__ import annotations

from dataclasses import dataclass

from .normaliser import tokenize

YES = {"yes", "yeah", "yep", "correct", "right", "ok", "okay", "agree",
       "haan", "han", "haa", "ha", "ji", "sahi", "theek", "thik", "thick", "bilkul",
       "avunu", "aunu", "sare", "sari", "correcte", "kareste",
       "हाँ", "हां", "हा", "जी", "सही", "ठीक", "बिल्कुल",
       "అవును", "సరే", "కరెక్ట్", "సరి", "ఔను"}
NO = {"no", "nope", "wrong", "incorrect", "not", "disagree",
      "nahi", "nahin", "nai", "nahee", "galat", "mat",
      "kaadu", "kadu", "ledu", "tappu", "thappu",
      "नहीं", "नही", "गलत", "मत",
      "కాదు", "లేదు", "తప్పు"}
BALANCE = {"baaki", "baki", "balance", "bakaya", "migilindi", "baakee",
           "बाकी", "बकाया", "బాకీ", "మిగిలింది", "బ్యాలెన్స్"}


# "I did not understand", "say it again", "I don't know": never a yes, and not a dispute.
CONFUSED = {"samajh", "samjha", "samjhi", "समझ", "ardham", "అర్థం", "understand", "understood",
            "pata", "पता", "teliyadu", "తెలియదు", "kya", "क्या", "emiti", "ఏమిటి", "enti", "what",
            "again", "repeat", "phir", "फिर", "dobara", "दोबारा", "malli", "మళ్ళీ", "baad", "later"}


@dataclass
class Intent:
    kind: str                 # yes | no | corrected_amount | balance | unclear | silence
    amount: int | None = None


def classify(reply: str, expected_amount: int | None = None) -> Intent:
    toks = tokenize(reply)
    if not toks:
        return Intent("silence")
    words = {t.text for t in toks if t.value is None}
    amounts = [t.value for t in toks if t.value is not None and t.value >= 10]

    if words & BALANCE:
        return Intent("balance")

    said_yes = bool(words & YES)
    said_no = bool(words & NO)

    if words & CONFUSED and all(a == expected_amount for a in amounts):
        return Intent("unclear")

    if said_yes and said_no:
        return Intent("unclear")

    other = [a for a in amounts if a != expected_amount]
    if other:
        # She named a different amount. That is a dispute even if she also said "yes".
        return Intent("corrected_amount", other[0])
    if said_no:
        return Intent("no")
    if said_yes:
        return Intent("yes", expected_amount if amounts else None)
    if amounts:
        # Only the matching amount, no yes or no word: a say-back.
        return Intent("yes", expected_amount)
    return Intent("unclear")
