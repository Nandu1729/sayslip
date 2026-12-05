"""On-server audio for Hindi prompts and code-mixed contractor recordings."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from array import array
from io import BytesIO
from math import ceil
from pathlib import Path

from starlette.concurrency import run_in_threadpool

from .extraction import needs_amount_transcription
from .normaliser import find_amounts


class SpeechUnavailable(Exception):
    """The app could not produce or transcribe audio."""


_RECOGNIZER = threading.Lock()
_DOCKER_MODEL = Path("/opt/sayslip/dragonfly.bin")
_LOCAL_SPEECH = Path(__file__).resolve().parent.parent / "data" / "speech"
_SAMPLE_RATE = 16000
_DECODE_SECONDS = 45      # one recognizer run; the page falls back to browser text after this
_RETRY_BUDGET = 12        # skip the slower second pass when the first took longer than this
_WAIT_FOR_RECOGNIZER = 8  # a finished recording waits this long for a running preview


def model_path() -> Path:
    configured = os.environ.get("WHISPER_MODEL_PATH")
    if configured:
        return Path(configured)
    return _DOCKER_MODEL if _DOCKER_MODEL.is_file() else _LOCAL_SPEECH / "dragonfly.bin"


def recognizer() -> str | None:
    return shutil.which("whisper-cli") or shutil.which(str(_LOCAL_SPEECH / "whisper-cli"))


def can_transcribe() -> bool:
    return bool(recognizer() and shutil.which("ffmpeg") and model_path().is_file())


def can_speak_hindi() -> bool:
    return bool(shutil.which("espeak-ng") or (shutil.which("say") and shutil.which("afconvert")))


def _run(command: list[str], timeout: int, data: bytes | None = None) -> None:
    try:
        subprocess.run(command, input=data, check=True, timeout=timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        raise SpeechUnavailable() from error


def _decode_audio(audio: bytes, target: Path) -> None:
    _run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe", "-i", "pipe:0",
          "-map", "0:a:0", "-ac", "1", "-ar", str(_SAMPLE_RATE), "-c:a", "pcm_s16le", str(target)],
         15, audio)


def _split_audio(audio: bytes, seconds: int) -> list[bytes]:
    with tempfile.TemporaryDirectory(prefix="sayslip-stt-") as directory:
        sample = Path(directory, "recording.wav")
        _decode_audio(audio, sample)
        clips = []
        with wave.open(str(sample)) as pcm:
            while frames := pcm.readframes(seconds * _SAMPLE_RATE):
                clip = BytesIO()
                with wave.open(clip, "wb") as output:
                    output.setparams(pcm.getparams())
                    output.writeframes(frames)
                clips.append(clip.getvalue())
        return clips


async def split_audio(audio: bytes, seconds: int) -> list[bytes]:
    return await run_in_threadpool(_split_audio, audio, seconds)


def _hindi_audio(text: str) -> bytes:
    text = text.replace("?", "।").replace("？", "।")
    with tempfile.TemporaryDirectory(prefix="sayslip-tts-") as directory:
        target = Path(directory, "prompt.wav")
        if shutil.which("espeak-ng"):
            _run(["espeak-ng", "-v", "hi", "-s", "145", "-w", str(target), "--stdin"], 15, text.encode("utf-8"))
        else:
            script = Path(directory, "prompt.txt")
            script.write_text(text, encoding="utf-8")
            aiff = Path(directory, "prompt.aiff")
            _run(["say", "-v", "Lekha", "-f", str(script), "-o", str(aiff)], 15)
            _run(["afconvert", "-f", "WAVE", "-d", "LEI16@22050", str(aiff), str(target)], 10)
        return target.read_bytes()


async def speak_hindi(text: str) -> bytes:
    return await run_in_threadpool(_hindi_audio, text)


def name_hint() -> str:
    """The roster in all three scripts, as context for the recognizer's spelling."""
    from . import db
    from .names import localized_names
    workers = db.selectable_workers()[:12]
    if not workers:
        return ""
    lines = [", ".join(localized_names(w["name"], tuple(w["aliases"]))[lang] for w in workers) + "."
             for lang in ("en", "hi", "te")]
    return " ".join(lines)


def _phrase_boundaries(samples: array) -> list[int]:
    """Find distinct spoken phrases so Whisper can detect each phrase's language."""
    window = _SAMPLE_RATE // 100
    audible = [offset for offset in range(0, len(samples), window)
               if any(abs(level) > 185 for level in samples[offset:offset + window])]
    if not audible:
        return [0, len(samples)]
    cuts = [0]
    for before, after in zip(audible, audible[1:]):
        midpoint = (before + after) // 2
        if (after - before >= 19 * window and midpoint - cuts[-1] >= 125 * window
                and audible[-1] - midpoint >= 100 * window):
            cuts.append(midpoint)
            if len(cuts) == 6:
                break
    return [*cuts, len(samples)]


def _trim_long_silence(phrase: array) -> array:
    first = next((i for i, sample in enumerate(phrase) if abs(sample) > 185), None)
    if first is None:
        return phrase
    trailing = next(i for i, sample in enumerate(reversed(phrase)) if abs(sample) > 185)
    padding = _SAMPLE_RATE // 4
    start = first - padding if first >= 2 * _SAMPLE_RATE else 0
    end = len(phrase) - trailing + padding if trailing >= 2 * _SAMPLE_RATE else len(phrase)
    return phrase[start:end]


def _decode_phrases(decoder: str, lang: str, longest: int, takes: list[Path]) -> list[str]:
    # The encoder normally processes a padded 30 seconds for each phrase.
    # Size it to the longest phrase with room for context around the speech.
    context = min(1500, max(512, ceil(longest / (_SAMPLE_RATE / 50)) + 64))
    command = [decoder, "-m", str(model_path()), "-l", lang, "-nt", "-nf", "-bs", "1", "-bo", "1",
               "-ac", str(context), "-t", str(min(6, os.cpu_count() or 1)), "-otxt"]
    if names := name_hint():
        # Whisper spells words it has just "seen" far more reliably: list the workers.
        command.extend(("--prompt", names))
    for take in takes:
        command.extend(("-f", str(take), "-of", str(take.with_suffix(""))))
    _run(command, _DECODE_SECONDS)
    return [result.read_text(encoding="utf-8", errors="replace").strip() if result.is_file() else ""
            for result in (take.with_suffix(".txt") for take in takes)]


def _retry_missing_amounts(
    decoder: str, longest: int, takes: list[Path], phrases: list[str]
) -> None:
    pending = [i for i, phrase in enumerate(phrases) if needs_amount_transcription(phrase)]
    if not pending:
        return
    slower = []
    tempo = 0.92
    padding = 0.3
    try:
        for i in pending:
            take = takes[i]
            retry = take.with_name(f"{take.stem}-slow.wav")
            _run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(take),
                  "-af", f"atempo={tempo},apad=pad_dur={padding}", str(retry)], 10)
            slower.append(retry)
        alternatives = _decode_phrases(decoder, "auto", ceil(longest / tempo + _SAMPLE_RATE * padding), slower)
    except SpeechUnavailable:
        return
    for i, alternative in zip(pending, alternatives):
        if any(amount >= 10 for amount in find_amounts(alternative)):
            phrases[i] = alternative


def _transcript(audio: bytes, lang: str, *, preview: bool = False) -> str:
    # A live preview never queues behind other work: if the recognizer is busy it returns
    # nothing and the page keeps showing the browser's own live text. A finished recording
    # waits briefly for a running preview, then gives up so the page can fall back.
    if not _RECOGNIZER.acquire(timeout=0 if preview else _WAIT_FOR_RECOGNIZER):
        if preview:
            return ""
        raise SpeechUnavailable()
    started = time.monotonic()
    try:
        text = _transcribe_locked(audio, lang, preview=preview)
    finally:
        _RECOGNIZER.release()
    print(f"sayslip: offline recognizer took {time.monotonic() - started:.1f}s "
          f"({'preview' if preview else 'full recording'})", flush=True)
    return text


def _transcribe_locked(audio: bytes, lang: str, *, preview: bool = False) -> str:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="sayslip-stt-") as directory:
        sample = Path(directory, "recording.wav")
        _decode_audio(audio, sample)
        with wave.open(str(sample)) as pcm:
            samples = array("h", pcm.readframes(pcm.getnframes()))
        if not any(abs(level) > 64 for level in samples):
            return ""
        # Previews decode the recording in one pass to stay quick.
        cuts = _phrase_boundaries(samples) if lang == "auto" and not preview else [0, len(samples)]
        decoder = recognizer()
        if not decoder:
            raise SpeechUnavailable()
        longest = 0
        takes = []
        for index, (start, end) in enumerate(zip(cuts, cuts[1:])):
            # A cut in the middle of a long pause can leave several seconds of
            # silence before the next words and confuse language detection.
            phrase = _trim_long_silence(samples[start:end])
            longest = max(longest, len(phrase))
            take = Path(directory, f"phrase-{index}.wav")
            with wave.open(str(take), "wb") as pcm:
                pcm.setparams((1, 2, _SAMPLE_RATE, 0, "NONE", "not compressed"))
                pcm.writeframes(phrase.tobytes())
            takes.append(take)
        phrases = _decode_phrases(decoder, lang, longest, takes)
        if lang == "auto" and not preview and time.monotonic() - started < _RETRY_BUDGET:
            _retry_missing_amounts(decoder, longest, takes, phrases)
        return " ".join(phrase if phrase.endswith((".", "।", "!", "?")) else phrase + "."
                        for phrase in phrases if phrase)


async def transcribe(audio: bytes, lang: str, *, preview: bool = False) -> str:
    if not can_transcribe():
        raise SpeechUnavailable()
    return await run_in_threadpool(_transcript, audio, lang, preview=preview)
