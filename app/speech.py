"""Speech providers.

browser (default, no key): the phone's own browser does speech-to-text and
text-to-speech through the Web Speech API, so the server never sees audio.

sarvam (optional, needs SARVAM_API_KEY): the server sends recorded audio to
Sarvam for transcription and returns Sarvam speech for the read-aloud. Better
for mixed Telugu, Hindi and English, and works in browsers without the Web
Speech API. Request shapes follow docs.sarvam.ai as read on 28 Nov 2026.
"""
from __future__ import annotations

import base64
import os

import httpx

LANG_CODES = {"te": "te-IN", "hi": "hi-IN", "en": "en-IN"}
SARVAM_URL = "https://api.sarvam.ai"


class KeyNotSet(Exception):
    pass


def provider() -> str:
    name = os.environ.get("SPEECH_PROVIDER", "browser").strip().lower()
    return name if name in ("browser", "sarvam") else "browser"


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
    # Without a key we fall back to the browser so the app always works.
    return {"provider": name, "key_set": key_set,
            "active": name if key_set else "browser"}


async def transcribe(audio: bytes, filename: str, lang: str) -> str:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{SARVAM_URL}/speech-to-text",
            headers={"api-subscription-key": _key()},
            files={"file": (filename or "audio.webm", audio)},
            data={"model": "saaras:v4", "mode": "codemix",
                  "language_code": LANG_CODES.get(lang, "unknown")})
    r.raise_for_status()
    return r.json().get("transcript", "")


async def speak(text: str, lang: str) -> bytes:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{SARVAM_URL}/text-to-speech",
            headers={"api-subscription-key": _key()},
            json={"text": text[:2500], "language_code": LANG_CODES.get(lang, "en-IN"),
                  "model": "bulbul:v3", "speaker": "shubh", "output_audio_codec": "mp3"})
    r.raise_for_status()
    return base64.b64decode(r.json()["audios"][0])
