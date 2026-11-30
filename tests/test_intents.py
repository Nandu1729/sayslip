import pytest

from app import service
from app.intents import classify

# 30 worker replies to "your wage today is 600 rupees. Is this correct?"
REPLIES = [
    # yes
    ("haan", "yes"), ("haan ji sahi hai", "yes"), ("avunu", "yes"), ("అవును", "yes"),
    ("हाँ ठीक है", "yes"), ("yes correct", "yes"), ("haan 600", "yes"), ("sare", "yes"),
    # no
    ("nahi", "no"), ("galat hai", "no"), ("kaadu", "no"), ("కాదు", "no"), ("नहीं", "no"), ("no wrong", "no"),
    # corrected amount
    ("nahi 700", "corrected_amount"), ("saat sau", "corrected_amount"), ("kaadu edu vandalu", "corrected_amount"),
    ("no it was 650", "corrected_amount"), ("नहीं साढ़े छह सौ", "corrected_amount"), ("haan 700", "corrected_amount"),
    # unclear
    ("kya", "unclear"), ("haan nahi", "unclear"), ("hello hello", "unclear"), ("emiti", "unclear"),
    ("not correct", "unclear"), ("pata nahi haan", "unclear"),
    # silence
    ("", "silence"), ("   ", "silence"), ("...", "silence"), ("?", "silence"),
]


@pytest.mark.parametrize("text,expected", REPLIES)
def test_intent(text, expected):
    assert classify(text, 600).kind == expected


def test_thirty_replies():
    assert len(REPLIES) == 30


def test_balance_question():
    assert classify("mera kitna baaki hai", 600).kind == "balance"
    assert classify("నా బాకీ ఎంత", 600).kind == "balance"


def _sent_entry(sentence="Lakshmi ki 600"):
    e = service.capture(sentence, 1)[0]
    return service.send([e["id"]])[0]


def test_matching_amount_in_confused_reply_does_not_seal():
    entry = _sent_entry("Ramesh ko 500")
    service.reply(entry["token"], "haan")
    reply = service.reply(entry["token"], "kya paanch sau")
    assert reply["intent"] == "unclear"
    assert reply["status"] == "sent"
    assert service.verify()["sealed"] == 0


@pytest.mark.parametrize("text,expected", REPLIES)
def test_zero_false_seals(text, expected):
    """The headline rule: only a clear yes may seal a wage line."""
    e = _sent_entry()
    service.reply(e["token"], "haan")              # consent
    out = service.reply(e["token"], text)
    sealed = service.get_entry(e["id"])["status"] == "confirmed"
    assert sealed == (expected == "yes"), f"{text!r} -> {out}"
