"""Sayslip: a voice-first wage receipt. HTTP routes only; rules live in service.py."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, service, speech
from .local_speech import SpeechUnavailable
from .names import localized_names
from .service import RuleError

WEB = Path(__file__).resolve().parent.parent / "web"
Language = Literal["en", "hi", "te"]
app = FastAPI(title="Sayslip")
app.mount("/static", StaticFiles(directory=WEB), name="static")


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

def _page(name: str) -> FileResponse:
    return FileResponse(WEB / name, headers={"Cache-Control": "no-cache"})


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
    worker_id: int | None = None
    worker_name: str | None = None
    wage: int | None = None
    advance: int | None = None
    deduction: int | None = None
    paid_today: int | None = None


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


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"speech": speech.status(),
            "sayback_limit": service.setting("SAYBACK_LIMIT", 1000),
            "escalation_hours": service.setting("ESCALATION_HOURS", 48),
            "demo_roster": db.demo_roster(),
            "workers": [{"id": w["id"], "name": w["name"], "lang": w["lang"],
                         "names": localized_names(w["name"], tuple(w["aliases"]))} for w in db.selectable_workers()],
            "contractors": [{**c, "names": localized_names(c["name"])}
                            for c in db.q("SELECT * FROM contractors ORDER BY id")]}


@app.post("/api/capture")
def capture(body: CaptureIn):
    captured = service.capture(body.text, body.contractor_id)
    demo = db.demo_roster()
    described = [e for e in captured if e["wage"] and (e["worker_name"] or demo)]
    return {"transcript": service.redact(body.text), "rows": [_public(e) for e in captured],
            "prompts": _prompts(described)}


@app.get("/api/entries")
def entries(contractor_id: int = 1):
    rows = db.q("SELECT id FROM entries WHERE contractor_id = ? ORDER BY id DESC LIMIT 100", (contractor_id,))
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
    return service.reply(token, body.text, body.lang)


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


@app.post("/api/demo/reset")
def reset():
    db.reset()
    return {"ok": True}


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...), lang: Literal["en", "hi", "te", "auto"] = Form("en"),
              preview: bool = False):
    limit = 12 * 1024 * 1024
    recording = await audio.read(limit + 1)
    if len(recording) > limit:
        raise RuleError("Recording is too large", 413)
    if not recording:
        return {"transcript": ""}
    text = await speech.transcribe(recording, audio.filename or "audio.webm", lang, preview=preview)
    return {"transcript": service.redact(text) if preview else text}


@app.post("/api/tts")
async def tts(body: SpeakIn):
    audio, media_type = await speech.speak(body.text, body.lang)
    return Response(audio, media_type=media_type, headers={"Cache-Control": "no-store"})
