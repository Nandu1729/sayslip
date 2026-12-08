// Speech in and out. Contractor recordings can use a multilingual server recognizer.
// Browsers only allow the microphone on https:// or localhost. Docker prints
// http://0.0.0.0:8000, which is neither, so send that to localhost.
if (location.hostname === "0.0.0.0") location.replace(location.href.replace("//0.0.0.0", "//localhost"));

import { getLanguage, languageCodes, t } from "./i18n.js";
export const secure = window.isSecureContext;
export let micProblem = secure ? "micError" : "micSecure";
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

export const api = async (path, options = {}) => {
  const r = await fetch(path, {
    ...options,
    headers: options.body && !(options.body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
    body: options.body && !(options.body instanceof FormData) ? JSON.stringify(options.body) : options.body,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || data.detail || `Request failed (${r.status})`);
  return data;
};

let statusPromise;
export const status = () => (statusPromise ||= api("/api/status").catch((error) => {
  statusPromise = null;
  throw error;
}));
// Waiting longer than this for the offline recognizer falls back to the browser's own text.
const SERVER_WAIT_MS = 30_000;
// Set when the offline recognizer was too slow on this computer. Later recordings
// then use the browser's recognizer directly instead of waiting again.
let serverTooSlow = false;
export const serverSpeechSlow = () => serverTooSlow;

// Which recognizer the contractor microphone uses when the offline one is installed:
// "both" compares the server's text (offline recognizer or Sarvam) with Chrome's and keeps
// the better wage rows, "browser" uses only Chrome's, "offline" only the server's.
export const ENGINES = ["both", "browser", "offline"];
let engine = "both";
try { if (ENGINES.includes(localStorage.getItem("sayslip.micEngine"))) engine = localStorage.getItem("sayslip.micEngine"); } catch {}
export const micEngine = () => engine;
export function setMicEngine(value) {
  if (!ENGINES.includes(value)) return;
  engine = value;
  try { localStorage.setItem("sayslip.micEngine", value); } catch {}
}
// What the last recording produced: which recognizer's text was kept, and the other text.
let lastResult = { source: "", other: "" };
export const lastHeard = () => lastResult;

// Name the real reason a microphone failed, so the fix is clear.
const MEDIA_ERRORS = { NotAllowedError: "micBlocked", SecurityError: "micBlocked", NotFoundError: "micMissing",
  OverconstrainedError: "micMissing", NotReadableError: "micBusy", AbortError: "micBusy" };
const SPEECH_ERRORS = { "not-allowed": "micBlocked", "service-not-allowed": "micBlocked", "audio-capture": "micMissing",
  network: "micNetwork", "language-not-supported": "micLanguageError" };

const recordingProvider = async (lang) => {
  const { active } = (await status()).speech;
  if (active === "local" && serverTooSlow) return null;
  if ((active === "local" || active === "sarvam") && engine === "browser") return null;
  return active === "sarvam" || (active === "local" && lang === "auto") ? active : null;
};

// The browser's recognizer, run beside the recording: it gives live text at once and a
// fallback transcript if the server is slow. Its errors are ignored here.
function browserShadow(lang, onText) {
  if (!SR) return { text: () => "", stop: () => {} };
  const rec = new SR();
  rec.lang = languageCodes[lang] || languageCodes.en;
  rec.interimResults = true;
  rec.continuous = true;
  let finalText = "", interim = "", active = true;
  rec.onresult = (ev) => {
    interim = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const piece = ev.results[i][0].transcript;
      if (ev.results[i].isFinal) finalText += piece + " "; else interim += piece;
    }
    onText((finalText + interim).trim());
  };
  rec.onerror = () => {};
  rec.onend = () => { if (active) { try { rec.start(); } catch { active = false; } } };
  try { rec.start(); } catch { active = false; }
  return {
    text: () => (finalText + interim).trim(),
    stop: () => { active = false; try { rec.stop(); } catch {} },
  };
}

export const canListen = async (lang) =>
  (await recordingProvider(lang)) ? !!(navigator.mediaDevices && window.MediaRecorder) : !!SR;

// Start listening. Returns { stop(): Promise<string>, done: Promise<string> }.
// `continuous` keeps the mic open until stop() (contractor); otherwise it ends
// by itself after the speaker pauses (worker).
export async function listen(lang, { onText = () => {}, onProcessing = () => {}, continuous = false, maxMs = 9000 } = {}) {
  if (!secure) throw new Error("micSecure");
  const provider = await recordingProvider(lang);
  if (provider) return listenServer(lang, { maxMs, continuous, onText, onProcessing, provider });
  if (!SR) throw new Error("micError");
  lastResult = { source: "browser", other: "" };

  const rec = new SR();
  rec.lang = languageCodes[lang] || languageCodes[getLanguage()];
  rec.interimResults = true;
  rec.continuous = continuous;
  let finalText = "", interim = "", stopped = false, finish;
  const done = new Promise((resolve) => (finish = resolve));

  rec.onresult = (ev) => {
    interim = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const t = ev.results[i][0].transcript;
      if (ev.results[i].isFinal) finalText += t + " "; else interim += t;
    }
    onText((finalText + interim).trim());
  };
  // "no-speech" is real silence. Anything else (permission refused, no network to
  // the speech service, unsupported language) means the mic cannot be used here.
  rec.onerror = (ev) => { if (ev.error !== "no-speech" && ev.error !== "aborted") { micProblem = SPEECH_ERRORS[ev.error] || "micError"; stopped = true; finish("__denied__"); } };
  const startedAt = Date.now();
  rec.onstart = () => { micProblem = ""; };
  rec.onend = () => {
    const text = (finalText + interim).trim();
    // An engine that gives up at once, with nothing heard, is not working here.
    if (!text && !stopped && Date.now() - startedAt < 1500) { micProblem ||= "micError"; return finish("__denied__"); }
    if (continuous && !stopped) { try { rec.start(); return; } catch (e) { /* fall through */ } }
    finish(text);
  };
  rec.start();
  const timer = continuous ? null : setTimeout(() => { try { rec.stop(); } catch (e) {} }, maxMs);
  done.then(() => clearTimeout(timer));
  return { done, stop: () => { stopped = true; try { rec.stop(); } catch (e) {} return done; } };
}

async function listenServer(lang, { maxMs, continuous, onText, onProcessing, provider }) {
  // Contractor dictation starts after playback stops. Keep quiet consonants
  // and short mixed-language syllables in the recording.
  const audio = lang === "auto"
    ? { echoCancellation: false, noiseSuppression: false, autoGainControl: false }
    : true;
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio }); }
  catch (error) {
    micProblem = MEDIA_ERRORS[error?.name] || "micError";
    throw error;
  }
  let latestServer = "";
  const shadow = continuous && (provider === "local" || engine === "both")
    ? browserShadow(getLanguage(), (text) => { if (!latestServer) onText(text); })
    : { text: () => "", stop: () => {} };
  let rec;
  try { rec = new MediaRecorder(stream); }
  catch (error) {
    stream.getTracks().forEach((track) => track.stop());
    throw error;
  }
  const chunks = [];
  let finish, preview;
  // Sarvam's REST previews are cumulative and must stay below its 30-second limit.
  const previewUntil = provider === "sarvam" ? Date.now() + 25_000 : Infinity;
  const done = new Promise((resolve) => (finish = resolve));
  const release = () => stream.getTracks().forEach((track) => track.stop());
  const recordingForm = (alternative = "") => {
    const form = new FormData();
    if (alternative) form.append("alternative", alternative);
    const extension = rec.mimeType.includes("mp4") ? "mp4" : rec.mimeType.includes("ogg") ? "ogg" : "webm";
    form.append("audio", new Blob(chunks, { type: rec.mimeType }), `audio.${extension}`);
    form.append("lang", lang);
    return form;
  };
  rec.ondataavailable = async (event) => {
    if (!event.data.size) return;
    chunks.push(event.data);
    if (!continuous || rec.state !== "recording" || preview || Date.now() >= previewUntil) return;
    const controller = new AbortController();
    preview = controller;
    try {
      const { transcript } = await api("/api/stt?preview=true", {
        method: "POST", body: recordingForm(), signal: controller.signal,
      });
      if (!controller.signal.aborted && rec.state === "recording" && transcript) {
        latestServer = transcript;
        onText(transcript);
      }
    } catch { /* A live preview may fail while the full recording still works. */ }
    finally { preview = null; }
  };
  rec.onerror = () => {
    micProblem = "micError";
    preview?.abort();
    shadow.stop();
    release();
    finish("__denied__");
  };
  rec.onstop = async () => {
    preview?.abort();
    release();
    lastResult = { source: "", other: "" };
    const fallback = () => shadow.text();
    if (!chunks.length) { shadow.stop(); return finish(fallback()); }
    onProcessing();
    // Give the browser recognizer a moment to finalise its last words, then send its
    // text with the recording so the server can keep whichever version reads better.
    await new Promise((resolve) => setTimeout(resolve, 700));
    shadow.stop();
    const alternative = engine === "both" ? fallback() : "";
    const controller = new AbortController();
    const slow = provider === "local" ? setTimeout(() => controller.abort(), SERVER_WAIT_MS) : null;
    try {
      const out = await api("/api/stt", { method: "POST", body: recordingForm(alternative), signal: controller.signal });
      lastResult = { source: out.source || provider, other: out.other || "" };
      finish(out.transcript || fallback());
    } catch {
      if (controller.signal.aborted) serverTooSlow = true;
      const text = fallback();
      lastResult = { source: "browser", other: "" };
      if (text) return finish(text);
      micProblem = controller.signal.aborted ? "micSlow" : "micError";
      finish("__denied__");
    } finally { clearTimeout(slow); }
  };
  try {
    if (continuous) rec.start(1800);
    else rec.start();
  }
  catch (error) { release(); throw error; }
  const stop = () => { if (rec.state !== "inactive") rec.stop(); return done; };
  const timer = continuous ? null : setTimeout(stop, maxMs);
  done.then(() => clearTimeout(timer));
  return { done, stop };
}

let playback, player, prepared;
const audioPlayer = () => (player ||= new Audio());

export function unlockPlayback() {
  const audio = audioPlayer();
  if (audio.src) return;
  // Start this element in the user's answer gesture so later prompts can use it.
  audio.src = "data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQIAAACAgA==";
  void audio.play().catch(() => {});
}

export function stopSpeaking() {
  playback?.abort();
}

function playUntilDone(signal, timeout, start, cancel) {
  return new Promise((resolve) => {
    if (signal.aborted) return resolve(false);
    const abort = () => {
      finish(false);
      cancel();
    };
    const timer = setTimeout(abort, timeout);
    function finish(played) {
      clearTimeout(timer);
      signal.removeEventListener("abort", abort);
      resolve(played);
    }
    signal.addEventListener("abort", abort, { once: true });
    try { start(finish); } catch { finish(false); }
  });
}

async function browserVoice(synth, lang) {
  if (!synth.getVoices().length) {
    await new Promise((resolve) => {
      const done = () => {
        clearTimeout(timer);
        synth.removeEventListener("voiceschanged", done);
        resolve();
      };
      const timer = setTimeout(done, 500);
      synth.addEventListener("voiceschanged", done, { once: true });
    });
  }
  const voices = synth.getVoices();
  const tag = (voice) => voice.lang.replaceAll("_", "-").toLowerCase();
  return voices.find((voice) => tag(voice) === languageCodes[lang].toLowerCase())
    || voices.find((voice) => tag(voice).split("-")[0] === lang);
}

// Return false when the requested voice cannot be played. Never substitute
// a voice from another language.
export async function speak(text, lang) {
  if (!text) return true;
  if (lang === "hi") text = text.replace(/[?？]+/g, "।");
  stopSpeaking();
  const controller = new AbortController();
  playback = controller;
  const { signal } = controller;
  try {
    if (lang === "hi" || await status().then((s) => s.speech.active === "sarvam", () => false)) {
      try {
        if (prepared?.text !== text || prepared.lang !== lang) {
          const response = await fetch("/api/tts", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text, lang }), signal,
          });
          if (response.ok) {
            const blob = await response.blob();
            if (signal.aborted) return false;
            if (prepared) URL.revokeObjectURL(prepared.url);
            prepared = { text, lang, url: URL.createObjectURL(blob) };
          }
        }
        if (prepared?.text === text && prepared.lang === lang) {
          const audio = audioPlayer();
          const played = await playUntilDone(signal, 90000, (finish) => {
            audio.onended = () => { if (audio.ended) finish(true); };
            audio.onerror = () => finish(false);
            audio.src = prepared.url;
            audio.play().catch(() => finish(false));
          }, () => audio.pause());
          if (played) return true;
        }
      } catch { /* The requested language may also have a browser voice. */ }
    }
    const synth = window.speechSynthesis;
    if (signal.aborted || !synth) return false;
    const voice = await browserVoice(synth, lang);
    if (!voice) return false;
    // Some Hindi voices drop sentences after an Indic punctuation mark.
    const sentences = lang === "hi" ? text.split(/[।॥]+/).map((s) => s.trim()).filter(Boolean) : [text];
    let allPlayed = true;
    for (const sentence of sentences) {
      if (signal.aborted) return false;
      const played = await playUntilDone(signal, 3000 + sentence.length * 110, (finish) => {
        const utterance = new SpeechSynthesisUtterance(sentence);
        utterance.lang = languageCodes[lang];
        utterance.voice = voice;
        utterance.rate = 0.92;
        utterance.onend = () => finish(true);
        utterance.onerror = () => finish(false);
        synth.speak(utterance);
      }, () => synth.cancel());
      allPlayed &&= played;
    }
    return allPlayed;
  } finally {
    if (playback === controller) playback = null;
  }
}

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const STATUS_ICON = { draft: "✎", sent: "…", confirmed: "✓", disputed: "!", needs_follow_up: "☎", escalated: "▲", open: "!", resolved: "✓" };
export const badge = (s) => `<span class="badge ${s}"><span aria-hidden="true">${STATUS_ICON[s] || ""}</span>${t(s)}</span>`;
export const MIC_SVG = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 15a3.5 3.5 0 0 0 3.5-3.5v-6a3.5 3.5 0 0 0-7 0v6A3.5 3.5 0 0 0 12 15Zm6-3.5a1 1 0 1 0-2 0 4 4 0 0 1-8 0 1 1 0 1 0-2 0 6 6 0 0 0 5 5.9V20H8.5a1 1 0 1 0 0 2h7a1 1 0 1 0 0-2H13v-2.6a6 6 0 0 0 5-5.9Z"/></svg>';

let toastTimer;
export function toast(message) {
  let el = document.querySelector(".toast");
  if (!el) { el = document.createElement("div"); el.className = "toast"; el.setAttribute("role", "status"); document.body.append(el); }
  el.textContent = message; el.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.add("hidden"), 4000);
}
