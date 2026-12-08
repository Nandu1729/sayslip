"""The contractor recording is heard by the offline recognizer and by Chrome; the better wage text wins."""
import pytest

from app import local_speech, service, speech


def test_complete_rows_beat_garbled_names():
    offline = "Lakshmi six hundred. Rames seven. Mary twelve hundred."
    browser = "Lakshmi 600 Ramesh 700 Mary 1200"
    assert service.better_transcript(offline, browser) == (browser, "browser")


def test_tie_keeps_the_server_text():
    text = "Lakshmi ki 600, Ramesh ko 700"
    assert service.better_transcript(text, "Lakshmi 600 Ramesh 700") == (text, "server")


def test_server_text_wins_when_browser_heard_less():
    offline = "లక్ష్మికి ఆరు వందలు, Ramesh ko saat sau"
    browser = "lucky ki aaru"
    assert service.better_transcript(offline, browser) == (offline, "server")


@pytest.mark.parametrize(("offline", "browser", "expected"), [
    ("", "Ramesh 700", ("Ramesh 700", "browser")),
    ("Ramesh 700", "", ("Ramesh 700", "server")),
    ("", "", ("", "server")),
])
def test_one_side_empty(offline, browser, expected):
    assert service.better_transcript(offline, browser) == expected


def test_score_counts_flagged_rows_lower():
    assert service.transcript_score("Lakshmi 600") > service.transcript_score("Lakshmi")
    assert service.transcript_score("nothing about wages") == 0


@pytest.fixture
def offline_heard(monkeypatch):
    heard = {"text": ""}

    async def transcribe(audio, filename, lang, *, preview=False):
        if heard["text"] is None:
            raise local_speech.SpeechUnavailable()
        return heard["text"]

    monkeypatch.setattr(speech, "transcribe", transcribe)
    return heard


def test_stt_returns_the_better_text_and_the_other(client, offline_heard):
    offline_heard["text"] = "Lakshmi six hundred. Rames seven."
    out = client.post("/api/stt", files={"audio": ("a.webm", b"x")},
                      data={"lang": "auto", "alternative": "Lakshmi 600 Ramesh 700"}).json()
    assert out == {"transcript": "Lakshmi 600 Ramesh 700", "source": "browser",
                   "other": "Lakshmi six hundred. Rames seven."}


def test_stt_without_alternative_is_unchanged(client, offline_heard):
    offline_heard["text"] = "Ramesh 700"
    out = client.post("/api/stt", files={"audio": ("a.webm", b"x")}, data={"lang": "auto"}).json()
    assert out == {"transcript": "Ramesh 700", "source": "server", "other": ""}


def test_stt_falls_back_to_browser_text_when_offline_fails(client, offline_heard):
    offline_heard["text"] = None
    out = client.post("/api/stt", files={"audio": ("a.webm", b"x")},
                      data={"lang": "auto", "alternative": "Ramesh 700"}).json()
    assert out["transcript"] == "Ramesh 700" and out["source"] == "browser"


def test_stt_preview_ignores_alternative(client, offline_heard):
    offline_heard["text"] = "Ramesh"
    out = client.post("/api/stt?preview=true", files={"audio": ("a.webm", b"x")},
                      data={"lang": "auto", "alternative": "Ramesh 700"}).json()
    assert out == {"transcript": "Ramesh"}
