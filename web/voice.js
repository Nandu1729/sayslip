// Speech in and out. Uses the browser's own speech engines by default (no key),
// or the server's Sarvam adapter when SPEECH_PROVIDER=sarvam and a key is set.
// Browsers only allow the microphone on https:// or localhost. Docker prints
// http://0.0.0.0:8000, which is neither, so send that to localhost.
if (location.hostname === "0.0.0.0") location.replace(location.href.replace("//0.0.0.0", "//localhost"));

const LANG = { te: "te-IN", hi: "hi-IN", en: "en-IN" };
export const secure = window.isSecureContext;
export let micProblem = secure ? "" : "The microphone only works on https:// or http://localhost. Open this page from one of those.";
const WHY = {
  "not-allowed": "Microphone permission is blocked. Click the lock icon in the address bar and allow the microphone.",
  "service-not-allowed": "Speech recognition is blocked in this browser. Use Google Chrome.",
  "network": "The browser's speech service could not be reached. Check the internet connection, or use Google Chrome.",
  "audio-capture": "No microphone was found on this device.",
  "language-not-supported": "This browser cannot recognise that language. Try another language chip or Google Chrome.",
};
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
export const status = () => (statusPromise ||= api("/api/status"));
const useServer = async () => (await status()).speech.active === "sarvam";

export const canListen = async () =>
  (await useServer()) ? !!(navigator.mediaDevices && window.MediaRecorder) : !!SR;

// Start listening. Returns { stop(): Promise<string>, done: Promise<string> }.
// `continuous` keeps the mic open until stop() (contractor); otherwise it ends
// by itself after the speaker pauses (worker).
export async function listen(lang, { onText = () => {}, continuous = false, maxMs = 9000 } = {}) {
  if (await useServer()) return listenServer(lang, { continuous, maxMs });
  if (!SR) { micProblem = "This browser has no speech recognition. Use Google Chrome."; throw new Error(micProblem); }
  if (!secure) throw new Error(micProblem);

  const rec = new SR();
  rec.lang = LANG[lang] || "en-IN";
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
  rec.onerror = (ev) => { if (ev.error !== "no-speech" && ev.error !== "aborted") { micProblem = WHY[ev.error] || `Speech recognition failed (${ev.error}).`; stopped = true; finish("__denied__"); } };
  const startedAt = Date.now();
  rec.onstart = () => { micProblem = ""; };
  rec.onend = () => {
    const text = (finalText + interim).trim();
    // An engine that gives up at once, with nothing heard, is not working here.
    if (!text && !stopped && Date.now() - startedAt < 1500) { micProblem ||= "Speech recognition stopped at once. Use Google Chrome and allow the microphone."; return finish("__denied__"); }
    if (continuous && !stopped) { try { rec.start(); return; } catch (e) { /* fall through */ } }
    finish(text);
  };
  rec.start();
  const timer = continuous ? null : setTimeout(() => { try { rec.stop(); } catch (e) {} }, maxMs);
  done.then(() => clearTimeout(timer));
  return { done, stop: () => { stopped = true; try { rec.stop(); } catch (e) {} return done; } };
}

async function listenServer(lang, { continuous, maxMs }) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const rec = new MediaRecorder(stream);
  const chunks = [];
  let finish;
  const done = new Promise((resolve) => (finish = resolve));
  rec.ondataavailable = (e) => chunks.push(e.data);
  rec.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    const form = new FormData();
    form.append("audio", new Blob(chunks, { type: rec.mimeType }), "audio.webm");
    form.append("lang", lang);
    try { finish((await api("/api/stt", { method: "POST", body: form })).transcript || ""); }
    catch (e) { finish(""); }
  };
  rec.start();
  const stop = () => { if (rec.state !== "inactive") rec.stop(); return done; };
  if (!continuous) setTimeout(stop, Math.min(maxMs, 6000));
  return { done, stop };
}

let currentAudio;
export function stopSpeaking() {
  if (window.speechSynthesis) speechSynthesis.cancel();
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
}

// Read text aloud. Always resolves, even when no voice is available: the text
// is on screen too, so the flow must never hang on audio.
export async function speak(text, lang) {
  if (!text) return;
  stopSpeaking();
  if (await useServer()) {
    try {
      const r = await fetch("/api/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, lang }) });
      if (r.ok) {
        const url = URL.createObjectURL(await r.blob());
        currentAudio = new Audio(url);
        await new Promise((resolve) => { currentAudio.onended = currentAudio.onerror = resolve; currentAudio.play().catch(resolve); });
        return;
      }
    } catch (e) { /* fall back to the browser voice */ }
  }
  if (!window.speechSynthesis) return;
  await new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = LANG[lang] || "en-IN";
    const voice = speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-").startsWith(lang));
    if (voice) u.voice = voice;
    u.rate = 0.92;
    u.onend = u.onerror = resolve;
    setTimeout(resolve, 3000 + text.length * 110); // some browsers never fire onend
    speechSynthesis.speak(u);
  });
}

export const hasVoice = (lang) =>
  !!window.speechSynthesis && speechSynthesis.getVoices().some((v) => v.lang.replace("_", "-").startsWith(lang));

export const rupees = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const STATUS_LABEL = { draft: "Draft", sent: "Waiting for answer", confirmed: "Sealed", disputed: "Needs fixing", needs_follow_up: "Meet in person", escalated: "Escalated", open: "Open", resolved: "Fixed" };
export const STATUS_ICON = { draft: "✎", sent: "…", confirmed: "✓", disputed: "!", needs_follow_up: "☎", escalated: "▲", open: "!", resolved: "✓" };
export const badge = (s) => `<span class="badge ${s}"><span aria-hidden="true">${STATUS_ICON[s] || ""}</span>${STATUS_LABEL[s] || s}</span>`;
export const MIC_SVG = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 15a3.5 3.5 0 0 0 3.5-3.5v-6a3.5 3.5 0 0 0-7 0v6A3.5 3.5 0 0 0 12 15Zm6-3.5a1 1 0 1 0-2 0 4 4 0 0 1-8 0 1 1 0 1 0-2 0 6 6 0 0 0 5 5.9V20H8.5a1 1 0 1 0 0 2h7a1 1 0 1 0 0-2H13v-2.6a6 6 0 0 0 5-5.9Z"/></svg>';

let toastTimer;
export function toast(message) {
  let el = document.querySelector(".toast");
  if (!el) { el = document.createElement("div"); el.className = "toast"; el.setAttribute("role", "status"); document.body.append(el); }
  el.textContent = message; el.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.add("hidden"), 4000);
}
