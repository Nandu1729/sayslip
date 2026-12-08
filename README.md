# Sayslip

**A wage receipt you can hear.** Built by Team NS for *India Runs on Voice* (Scaler × Wispr Flow), in the livelihoods and small business track. [Hackathon](https://hackos.scaler.com/wispr/)

A contractor keeps the construction site's wage register. When workers lack a copy they can understand, a later dispute over an advance or deduction is hard to resolve.

[Pitch deck (PDF)](docs/pitch-deck.pdf) · [Demo script](docs/demo-script.md) · [Evaluation results](docs/eval.md) · [Finale runbook](docs/finale-runbook.md)

1. **The contractor dictates wages** in Hindi, Telugu, English, or a mix. A live transcript updates during recording. After stopping, the contractor reviews each name and amount and sends one wage call or the whole batch.
2. **The worker opens a private link**, chooses a language for the browser-based call, and hears the wage after saying she can talk freely.
3. **A clear yes confirms the wage.** Amounts above ₹1,000 require the worker to repeat the amount. A no opens a dispute for the contractor to correct and resend.
4. **The builder sees** sealed, disputed and pending wage lines by contractor, can verify the seals, and can download the register as a spreadsheet file.

## Run it

```bash
docker compose up
```

Open [localhost:8000](http://localhost:8000) and allow microphone access. Docker Compose runs with the default configuration and needs no API key.

Use Chrome on desktop or Android for the voice demo. The first Docker build downloads the approximately 547 MiB recognition model and supplies a Hindi voice. Sample and typed input can also create draft wages.

### Run on a Mac without Docker (best microphone)

Docker on a Mac runs the offline recognizer on the processor alone, which is slow. Without Docker, the microphone uses Chrome's own recognizer: fast and accurate for Hindi-English, and it needs internet.

```bash
scripts/run-mac.sh --tunnel
```

The script makes a `.venv`, installs the requirements and starts the app on [localhost:8000](http://localhost:8000). With `--tunnel` it also opens a free public HTTPS address through `cloudflared` (`brew install cloudflared`, no account), and every QR code and worker link points there, so a phone on any network can open it without a certificate warning. Without `--tunnel`, phones on the same Wi-Fi use `https://<this Mac>:8443`.

### Try the loop in one minute

1. Open **Contractor** and choose the page language at the top right. Tap the microphone and say “లక్ష్మికి six hundred, advance एक सौ. रमेश को सात सौ.” Watch the live transcript, then tap again to finish. You can also use a sample.
2. Review the draft names and amounts. Use **Confirm name and wage** to resolve a flagged row. Use **Send wage call** beside a ready row or **Send wage calls** for the full batch. Then choose **Open Lakshmi’s phone**.
3. Tap **Answer** and choose **తెలుగు**. Say "avunu" (yes) twice: once to say you can talk freely, once to confirm. The line is sealed.
4. On Ramesh's phone, choose **हिन्दी** and say "nahi, aath sau" after consent. The dispute appears for the contractor and the builder.
5. Open **Builder** and tap **Verify all seals**.

For two devices, Docker Compose also serves the app on HTTPS at port 8443, so a phone on the same Wi-Fi can use its microphone: open `https://<laptop address>:8443/contractor` on the laptop and accept the certificate warning. Each sent row has **Show QR**, **WhatsApp** and **Copy link** for getting the private link onto the worker’s phone. Set `PUBLIC_URL` when the app is reached through a tunnel. The [finale runbook](docs/finale-runbook.md) has the steps.

## What makes it trustworthy

| Rule | Where it lives |
|---|---|
| A clear yes is required to seal. | `app/intents.py`, `app/service.py`, and the [40-case reply evaluation](docs/eval.md) |
| Above ₹1,000 the worker must say the amount herself. "Yes" is not enough. | `service.reply`, `SAYBACK_LIMIT` |
| The wage parser extracts amounts from the transcript and flags uncertain rows for review. | `app/normaliser.py`, `app/extraction.py` |
| Unclear names and amounts require review before sending. A hand edit that takes off more than the wage is flagged too. | `app/extraction.py`, `service.edit_entry`, `service.send` |
| Sealed records are append-only and hash-chained (SHA-256). | `service.seal`, database triggers in `app/db.py`, `service.verify` |
| Transcript storage and server-side live previews mask supported ID, OTP and account number patterns. | `service.redact`, `app/main.py` |
| Amounts are shown to the worker only after she says she can talk freely. | `web/worker.html` |

## Languages

The top-right selector controls the page, name script and wage readback. With Dragonfly or Sarvam, the contractor microphone detects Hindi, Telugu and English independently of that selection. The live transcript shows what the recognizer hears. The full recording is processed when the contractor stops, and the wage summary appears in the selected language. In browser-only mode the microphone follows the page language, and typed entry accepts mixed sentences.

The prototype uses five demo names. The contractor can speak a name in any supported language or select it on the draft. Sayslip displays and reads names in the selected language. If it flags an adjustment amount, review it before sending.

The worker chooses Hindi, Telugu or English after answering each call, including when a corrected wage is sent again. The selected language controls the written prompts, audio and microphone. The server synthesizes each complete Hindi prompt as an audio file using eSpeak NG in Docker or the installed Lekha voice on macOS. The call waits for playback to finish before listening. Tap **फिर सुनें** to replay the prompt.

The parser handles English, Hindi and Telugu number words, fractions such as *saade saat sau* (750), and Indian digit grouping such as `1,50,000`. See `app/normaliser.py`.

The Telugu and Hindi voice lines in `config/templates.json` and the Telugu number spellings are drafts and should be checked by a native speaker before real use.

## Configuration

All optional. See `.env.example`.

| Variable | Default | Meaning |
|---|---|---|
| `SPEECH_PROVIDER` | `auto` | Uses Sarvam with a key, then the available local recognizer, then browser speech. Set `browser`, `local`, or `sarvam` to choose explicitly. |
| `SARVAM_API_KEY` | not set | Enables Sarvam for speech recognition and playback where configured. |
| `DEMO_ROSTER_ONLY` | `1` | Limit new wage drafts to the demo roster. Set `0` to allow free-form names. |
| `WHISPER_MODEL_PATH` | Docker model or `data/speech/dragonfly.bin` | Overrides the offline model path. Docker Compose supplies both the model and `whisper-cli`. A native install can put both in `data/speech/` and use FFmpeg from `PATH`. |
| `PUBLIC_URL` | not set | The HTTPS address phones use to reach the app. Worker links and QR codes use it. |
| `SAYBACK_LIMIT` | `1000` | Wages above this must be said back by the worker. |
| `ESCALATION_HOURS` | `48` | Unfixed disputes older than this go to the builder. |
| `LINK_TTL_HOURS` | `24` | How long a worker's private link is valid. |

The Sarvam adapter (`app/speech.py`) follows Sarvam's published REST documentation but has not been run against the live service yet, because no key was available during the build.

## Develop and test

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pytest -q
```

```bash
uvicorn app.main:app --reload --port 8000
```

```bash
python scripts/eval.py
```

`scripts/eval.py` scores the pipeline on the sentences in `samples/` and writes [docs/eval.md](docs/eval.md) with numbers from that run, including a held-out set that was never used to tune the rules.

The project passes 363 automated tests without API keys or network access. The suite covers amount parsing, mixed-language transcripts, wage review and sending, worker replies, disputes, seal integrity, link expiry and the HTTP API.

## Layout

```
app/normaliser.py   spoken amounts to integers
app/extraction.py   wage sentence to rows
app/intents.py      worker reply to yes / no / corrected amount / unclear / silence
app/service.py      status machine, conversation, sealing, disputes, dashboard
app/speech.py       speech provider routing and optional Sarvam adapter
app/local_speech.py local multilingual recognition and Hindi synthesis
app/db.py           SQLite schema and demo people
app/main.py         HTTP routes
web/                contractor, worker and builder screens (plain HTML, CSS, JS)
config/templates.json  the lines the worker hears, per language
samples/            evaluation sentences and replies
scripts/eval.py     the evaluation harness
tests/              the test suite
docs/               pitch deck, demo script, evaluation results and finale runbook
```

## Limits of this prototype

- One demo site with two contractors and five selectable demo workers. Worker access uses private, expiring links. The prototype has no login.
- The lightweight Docker image used by the Render blueprint omits the offline model. Set a Sarvam key for mixed-language audio on that deployment.
- The seal stores the worker’s reply transcript. Audio is processed for recognition. Wage calls run in the browser, with links for manual sharing.
- Escalation appears in the builder view and the log. The contractor shares each link by QR code, WhatsApp or copy. Automated SMS, WhatsApp and phone delivery are planned.
- Mixed-language audio was checked with synthetic recordings in Chrome. Real-world recognition accuracy and field usability still need evaluation.

Offline recognition uses [Dragonfly](https://huggingface.co/balasriharsha/dragonfly), a fine-tuned Whisper model, through [whisper.cpp](https://github.com/ggml-org/whisper.cpp).

## Team NS

Nanda Kishore Arra · Lokasani Sai Sree
