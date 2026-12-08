"""Sayslip: a voice-first wage receipt. HTTP routes only; rules live in service.py."""
from __future__ import annotations

import csv
import hashlib
import logging
import io
import os
import re
from pathlib import Path
from typing import Literal

import httpx
import segno
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import backup, db, service, speech
from .local_speech import SpeechUnavailable
from .names import localized_names
from .service import RuleError

WEB = Path(__file__).resolve().parent.parent / "web"
Language = Literal["en", "hi", "te"]
MAX_CAPTURE_CHARS = 6000     # several minutes of dictation; longer input is not a wage sentence
MAX_REPLY_CHARS = 500
app = FastAPI(title="Sayslip")


class _QuietPolling(logging.Filter):
    """Leave the pages' every-few-seconds refresh out of the log so real events stay visible."""
    NOISY = ("GET /api/entries", "GET /api/dashboard", "GET /api/health", "GET /api/status",
             "GET /api/confirm/", "POST /api/stt?preview=true")

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return not (any(path in message for path in self.NOISY) and '" 200' in message)


logging.getLogger("uvicorn.access").addFilter(_QuietPolling())
def _web_version() -> str:
    """A fingerprint of the page code. A new version gets new script addresses, so a
    browser never mixes a fresh page with scripts it cached from an older version."""
    digest = hashlib.sha256()
    for path in sorted(WEB.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(WEB).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


WEB_VERSION = _web_version()
ASSETS = f"/assets/{WEB_VERSION}"


class _Assets(StaticFiles):
    """Versioned page scripts and styles: safe to cache, because a change moves the address."""
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


class _Static(StaticFiles):
    """The old unversioned address, kept for bookmarks; always checked with the server."""
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount(ASSETS, _Assets(directory=WEB), name="assets")
app.mount("/static", _Static(directory=WEB), name="static")


@app.exception_handler(RuleError)
async def _rule_error(_: Request, exc: RuleError) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=exc.code)


@app.exception_handler(speech.KeyNotSet)
async def _key_not_set(_: Request, exc: speech.KeyNotSet) -> JSONResponse:
    return JSONResponse({"error": f"Key not set: {exc}"}, status_code=503)


@app.exception_handler(httpx.HTTPError)
async def _provider_down(_: Request, exc: httpx.HTTPError) -> JSONResponse:
    return JSONResponse({"error": "The speech service did not answer. Using the phone's own voice."},
                        status_code=502)


@app.exception_handler(SpeechUnavailable)
async def _speech_unavailable(_: Request, exc: SpeechUnavailable) -> JSONResponse:
    return JSONResponse({"error": "Audio processing is unavailable"}, status_code=503)


# --- pages -------------------------------------------------------------------

def _page(name: str) -> Response:
    html = (WEB / name).read_text("utf-8").replace('"/static/', f'"{ASSETS}/')
    return Response(html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})


@app.get("/")
def home():
    return _page("index.html")


@app.get("/contractor")
def contractor_page():
    return _page("contractor.html")


@app.get("/worker/{token}")
def worker_page(token: str):
    return _page("worker.html")


@app.get("/builder")
def builder_page():
    return _page("builder.html")


# --- API ---------------------------------------------------------------------

class CaptureIn(BaseModel):
    text: str
    contractor_id: int = 1


class EditIn(BaseModel):
    worker_id: int | None = Field(None, ge=0, le=2**31)
    worker_name: str | None = Field(None, max_length=120)
    wage: float | None = None
    advance: float | None = None
    deduction: float | None = None
    paid_today: float | None = None


class SendIn(BaseModel):
    ids: list[int]


class ReplyIn(BaseModel):
    text: str = ""
    lang: Language | None = None


class SpeakIn(BaseModel):
    text: str = Field(max_length=2500)
    lang: Language = "en"


def _public(e: dict) -> dict:
    """An entry as the contractor and builder see it."""
    keep = ("id", "contractor_id", "worker_id", "worker_name", "worker_lang", "day", "wage",
            "advance", "deduction", "paid_today", "status", "flag", "transcript", "token")
    return {**{k: e.get(k) for k in keep}, "worker_names": service.worker_names(e)}


def _prompts(entries: list[dict]) -> dict[str, str]:
    return {lang: service.readback(entries, lang) for lang in ("en", "hi", "te")}


_ORIGIN = re.compile(r"https?://[A-Za-z0-9.\-]{1,200}(:\d{1,5})?")


def _public_url() -> str:
    """The address phones should use to reach this app, when the operator has set one."""
    url = os.environ.get("PUBLIC_URL", "").strip().rstrip("/")
    return url if url.startswith(("http://", "https://")) else ""


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"speech": speech.status(),
            "sayback_limit": service.setting("SAYBACK_LIMIT", 1000),
            "escalation_hours": service.setting("ESCALATION_HOURS", 48),
            "demo_roster": db.demo_roster(),
            "public_url": _public_url(),
            "workers": [{"id": w["id"], "name": w["name"], "lang": w["lang"],
                         "names": localized_names(w["name"], tuple(w["aliases"]))} for w in db.selectable_workers()],
            "contractors": [{**c, "names": localized_names(c["name"])}
                            for c in db.q("SELECT * FROM contractors ORDER BY id")]}


@app.post("/api/capture")
def capture(body: CaptureIn):
    if len(body.text) > MAX_CAPTURE_CHARS:
        raise RuleError("That was too long. Say the wages in smaller groups.", 413)
    if not db.one("SELECT id FROM contractors WHERE id = ?", (body.contractor_id,)):
        raise RuleError("Contractor not found", 404)
    captured = service.capture(body.text, body.contractor_id)
    demo = db.demo_roster()
    described = [e for e in captured if e["wage"] and (e["worker_name"] or demo)]
    return {"transcript": service.redact(body.text), "rows": [_public(e) for e in captured],
            "prompts": _prompts(described)}


@app.get("/api/entries")
def entries(contractor_id: int = 1, current: bool = False):
    # `current`: today's lines plus anything from earlier days that still needs action.
    # Sealed lines from past days stay in the builder view, history and export.
    where = "contractor_id = ?" + (" AND (day >= ? OR status != 'confirmed')" if current else "")
    args = (contractor_id, db.today()) if current else (contractor_id,)
    rows = db.q(f"SELECT id FROM entries WHERE {where} ORDER BY id DESC LIMIT 100", args)
    out = []
    for r in rows:
        e = _public(service.get_entry(r["id"]))
        d = db.one("SELECT claimed_amount, reply_transcript FROM disputes WHERE entry_id = ? "
                   "AND status != 'resolved' ORDER BY id DESC LIMIT 1", (e["id"],))
        e["dispute"] = d
        out.append(e)
    return {"entries": out}


@app.patch("/api/entries/{entry_id}")
def edit(entry_id: int, body: EditIn):
    e = service.edit_entry(entry_id, body.model_dump())
    if body.worker_name is not None or body.worker_id is not None:
        return {**_public(e), "prompts": _prompts([e])}
    return _public(e)


@app.delete("/api/entries/{entry_id}")
def delete(entry_id: int):
    service.delete_draft(entry_id)
    return {"ok": True}


@app.post("/api/entries/send")
def send(body: SendIn):
    sent = service.send(body.ids)
    return {"sent": [_public(e) for e in sent], "prompts": _prompts(sent)}


@app.get("/api/confirm/{token}")
def confirm(token: str, lang: Language | None = None):
    e = service.entry_by_token(token)
    lang = lang or e["worker_lang"]
    names = service.worker_names(e)
    contractor_names = localized_names(e["contractor_name"])
    return {"worker_name": names[lang], "worker_names": names, "lang": lang,
            "contractor_name": contractor_names[lang], "contractor_names": contractor_names, "day": e["day"],
            "wage": e["wage"], "advance": e["advance"], "deduction": e["deduction"],
            "paid_today": e["paid_today"], "status": e["status"], "stage": e["stage"],
            "say": service.prompt_for(e, lang) if e["status"] == "sent" else ""}


@app.post("/api/confirm/{token}/reply")
def confirm_reply(token: str, body: ReplyIn):
    return service.reply(token, body.text[:MAX_REPLY_CHARS], body.lang)


@app.get("/api/confirm/{token}/history")
def confirm_history(token: str, lang: Language | None = None):
    return service.history(token, lang)


@app.get("/api/balance/{worker_id}")
def balance(worker_id: int):
    return {"worker_id": worker_id, "balance": service.balance(worker_id)}


@app.get("/api/dashboard")
def dashboard():
    return service.dashboard()


@app.post("/api/jobs/escalate")
def escalate():
    return {"escalated": service.escalate()}


@app.get("/api/verify")
def verify():
    return service.verify()


@app.get("/api/qr/{token}")
def qr(token: str, request: Request, base: str = ""):
    """A QR code for one worker's private link, so a second phone can open the wage call."""
    service.entry_by_token(token)
    # The page passes its own address, which is right even behind a tunnel or proxy.
    if not _ORIGIN.fullmatch(base):
        base = str(request.base_url).rstrip("/")
    base = _public_url() or base
    out = io.BytesIO()
    segno.make(f"{base}/worker/{token}", error="m").save(out, kind="svg", scale=8, border=3,
                                                         dark="#0b1f17", light="#ffffff")
    return Response(out.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@app.get("/api/export.csv")
def export():
    """The wage register as a spreadsheet file: every sent line with its seal."""
    out = io.StringIO()
    writer = csv.writer(out)
    rows = service.register()
    writer.writerow(service.REGISTER_COLUMNS)
    for row in rows:
        writer.writerow([_cell(row[c]) for c in service.REGISTER_COLUMNS])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="sayslip-register.csv"',
                             "Cache-Control": "no-store"})


def _cell(value) -> str | int:
    # Spreadsheet programs run cells that start with these characters as formulas.
    if isinstance(value, str) and value[:1] in "=+-@\t\r":
        return "'" + value
    return "" if value is None else value


@app.post("/api/demo/history")
def demo_history():
    """Fill in sealed past days for the demo workers, to show the worker's wage history."""
    if not db.demo_roster():
        raise RuleError("Sample days are only for the demo roster", 403)
    return {"added": service.seed_demo_history()}


class ResetIn(BaseModel):
    confirm: str = ""


@app.post("/api/demo/reset")
def reset(body: ResetIn | None = None):
    """Wipe the demo data. Needs the word RESET, and keeps a backup copy first."""
    if os.environ.get("ALLOW_DEMO_RESET", "1") == "0":
        raise RuleError("Reset is turned off on this server", 403)
    if not body or body.confirm.strip().upper() != "RESET":
        raise RuleError("Type RESET to confirm", 422)
    saved = backup.backup("before-reset")
    return {"ok": True, "removed": db.reset(), "backup": saved.name}


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...), lang: Literal["en", "hi", "te", "auto"] = Form("en"),
              alternative: str = Form(""), preview: bool = False):
    """Transcribe a recording. `alternative` is what the browser's own recognizer heard;
    the reply keeps whichever text gives better wage rows and returns the other too."""
    limit = 12 * 1024 * 1024
    recording = await audio.read(limit + 1)
    if len(recording) > limit:
        raise RuleError("Recording is too large", 413)
    alternative = alternative[:MAX_CAPTURE_CHARS]
    if not recording:
        return {"transcript": alternative, "source": "browser", "other": ""}
    try:
        text = await speech.transcribe(recording, audio.filename or "audio.webm", lang, preview=preview)
    except Exception:
        if preview or not alternative.strip():
            raise
        text = ""
    if preview:
        return {"transcript": service.redact(text)}
    chosen, source = service.better_transcript(text, alternative)
    other = alternative if source == "server" else text
    return {"transcript": chosen, "source": source,
            "other": other.strip() if other.strip() != chosen.strip() else ""}


@app.post("/api/tts")
async def tts(body: SpeakIn):
    audio, media_type = await speech.speak(body.text, body.lang)
    return Response(audio, media_type=media_type, headers={"Cache-Control": "no-store"})
