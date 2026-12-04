"""Route multilingual dictation and complete Hindi audio to available speech engines."""
from __future__ import annotations

import base64
import json
import os

import httpx

from . import db, local_speech

LANG_CODES = {"te": "te-IN", "hi": "hi-IN", "en": "en-IN"}
SARVAM_URL = "https://api.sarvam.ai"


class KeyNotSet(Exception):
    pass


def provider() -> str:
    name = os.environ.get("SPEECH_PROVIDER", "auto").strip().lower()
    if name in ("browser", "sarvam", "local"):
        return name
    try:
        _key()
    except KeyNotSet:
        return "local" if local_speech.can_transcribe() else "browser"
    return "sarvam"


def _key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key or key.startswith("your-"):
        raise KeyNotSet("SARVAM_API_KEY is not set")
    return key


def status() -> dict:
    name = provider()
    key_set = True
    if name == "sarvam":
        try:
            _key()
        except KeyNotSet:
            key_set = False
    active = name
    if (name == "sarvam" and not key_set) or (name == "local" and not local_speech.can_transcribe()):
        active = "browser"
    return {"provider": name, "key_set": key_set, "active": active}


async def transcribe(audio: bytes, filename: str, lang: str, *, preview: bool = False) -> str:
    if status()["active"] == "local":
        return await local_speech.transcribe(audio, lang, preview=preview)
    code = LANG_CODES.get(lang, "unknown")
    data = {"model": "saaras:v4", "mode": "codemix" if code == "unknown" else "transcribe",
            "language_code": code}
    if lang == "auto" and db.demo_roster():
        names = [alias for _, name, _, aliases in db.DEMO_WORKERS for alias in [name, *aliases]]
        data["keyterms"] = json.dumps(list(dict.fromkeys(names))[:50], ensure_ascii=False)
    headers = {"api-subscription-key": _key()}
    async with httpx.AsyncClient(timeout=30) as client:
        async def recognise(clip: bytes, name: str) -> httpx.Response:
            return await client.post(f"{SARVAM_URL}/speech-to-text", headers=headers,
                                     files={"file": (name, clip)}, data=data)

        result = await recognise(audio, filename or "audio.webm")
        if not preview and result.status_code == 400:
            error = result.text.casefold()
            if "duration" in error and "30 seconds" in error:
                # Sarvam's synchronous endpoint caps each clip at 30 seconds.
                phrases = []
                for clip in await local_speech.split_audio(audio, 25):
                    part = await recognise(clip, "audio.wav")
                    part.raise_for_status()
                    if phrase := part.json().get("transcript"):
                        phrases.append(phrase)
                return " ".join(phrases)
        result.raise_for_status()
        return result.json().get("transcript", "")


async def speak(text: str, lang: str) -> tuple[bytes, str]:
    if lang == "hi" and local_speech.can_speak_hindi():
        try:
            return await local_speech.speak_hindi(text), "audio/wav"
        except local_speech.SpeechUnavailable:
            if status()["active"] != "sarvam":
                raise
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{SARVAM_URL}/text-to-speech",
            headers={"api-subscription-key": _key()},
            json={"text": text, "language_code": LANG_CODES.get(lang, "en-IN"),
                  "model": "bulbul:v3", "speaker": "shubh", "output_audio_codec": "mp3"})
    r.raise_for_status()
    return base64.b64decode(r.json()["audios"][0]), "audio/mpeg"
