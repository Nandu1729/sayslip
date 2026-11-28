"""Sayslip: a voice-first wage receipt. HTTP routes only; rules live in service.py."""
from __future__ import annotations

from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, service, speech
from .service import RuleError

WEB = Path(__file__).resolve().parent.parent / "web"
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
    wage: int | None = None
    advance: int | None = None
    deduction: int | None = None
    paid_today: int | None = None


class SendIn(BaseModel):
    ids: list[int]


class ReplyIn(BaseModel):
    text: str = ""


class SpeakIn(BaseModel):
    text: str
    lang: str = "en"


def _public(e: dict) -> dict:
    """An entry as the contractor and builder see it."""
    keep = ("id", "contractor_id", "worker_id", "worker_name", "worker_lang", "day", "wage",
            "advance", "deduction", "paid_today", "status", "flag", "transcript", "token")
    return {k: e.get(k) for k in keep}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"speech": speech.status(),
            "sayback_limit": service.setting("SAYBACK_LIMIT", 1000),
            "escalation_hours": service.setting("ESCALATION_HOURS", 48),
            "workers": [{"id": w["id"], "name": w["name"], "lang": w["lang"]} for w in db.workers()],
            "contractors": db.q("SELECT * FROM contractors ORDER BY id")}


@app.post("/api/capture")
def capture(body: CaptureIn):
    return {"transcript": body.text, "rows": [_public(e) for e in service.capture(body.text, body.contractor_id)]}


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
    return _public(service.edit_entry(entry_id, body.model_dump()))


@app.delete("/api/entries/{entry_id}")
def delete(entry_id: int):
    service.delete_draft(entry_id)
    return {"ok": True}


@app.post("/api/entries/send")
def send(body: SendIn):
    return {"sent": [_public(e) for e in service.send(body.ids)]}


@app.get("/api/confirm/{token}")
def confirm(token: str):
    e = service.entry_by_token(token)
    return {"worker_name": e["worker_name"], "lang": e["worker_lang"],
            "contractor_name": e["contractor_name"], "day": e["day"],
            "wage": e["wage"], "advance": e["advance"], "deduction": e["deduction"],
            "paid_today": e["paid_today"], "status": e["status"], "stage": e["stage"],
            "say": service.prompt_for(e) if e["status"] == "sent" else ""}


@app.post("/api/confirm/{token}/reply")
def confirm_reply(token: str, body: ReplyIn):
    return service.reply(token, body.text)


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
async def stt(audio: UploadFile = File(...), lang: str = Form("en")):
    text = await speech.transcribe(await audio.read(), audio.filename or "audio.webm", lang)
    return {"transcript": text}


@app.post("/api/tts")
async def tts(body: SpeakIn):
    return Response(await speech.speak(body.text, body.lang), media_type="audio/mpeg")
