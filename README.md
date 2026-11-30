# Sayslip

**A wage receipt you can hear.** Built by Team NS for *India Runs on Voice* (Scaler × Wispr Flow), Round 2. Theme: Livelihoods and small business.

A daily-wage construction worker is paid from a register she often cannot read. Advances and deductions are settled from memory, and a dispute weeks later is her word against the contractor's.

With Sayslip:

1. **The contractor speaks** the day's wages in mixed Telugu, Hindi and English: *"Lakshmi ki 600, advance 100. Ramesh ko saat sau."* Rows appear. No typing.
2. **Each worker hears her own line** on her phone, in her language, and answers by voice: yes, no, or the amount she believes is right.
3. **A clear yes seals the line.** A no becomes a dispute that goes back to the contractor, is fixed, and is read to her again.
4. **The builder sees** sealed, disputed and pending wage days per contractor, and can re-check every seal.

## Run it

```bash
docker compose up
```

Open **http://localhost:8000** (not `0.0.0.0:8000`: browsers block the microphone there). No `.env` file and no API keys are needed.

Allow the microphone in Chrome (desktop or Android). Docker Compose bundles the multilingual contractor recognizer and a Hindi voice. The first Docker build downloads the approximately 547 MiB recognition model. The wage flow also works with sample and typed input.

### Try the loop in one minute

1. Open **Contractor**. Tap the microphone and say a wage sentence, or tap a sample.
2. Review the draft names and amounts. Choose a demo worker if the name was unclear, tap **Confirm name and wage**, then **Send wage calls** and **Open Lakshmi's phone**.
3. Tap **Answer** and choose **తెలుగు**. Say "avunu" (yes) twice: once to say you can talk freely, once to confirm. The line is sealed.
4. On Ramesh's phone, choose **हिन्दी** and say "nahi, aath sau" after consent. The dispute appears for the contractor and the builder.
5. Open **Builder** and tap **Verify all seals**.

To use two real phones, the app must be served over HTTPS (browsers only allow the microphone on HTTPS or localhost). Deploy it or use a tunnel, then open the worker link on the second phone.

## What makes it trustworthy

| Rule | Where it lives |
|---|---|
| Only a clear yes seals. Silence, noise, mixed answers and errors never do. | `app/intents.py`, `app/service.py`, proved by `tests/test_intents.py` over 30 replies |
| Above ₹1,000 the worker must say the amount herself. "Yes" is not enough. | `service.reply`, `SAYBACK_LIMIT` |
| Every amount in a row was actually spoken. Nothing is generated. | `app/extraction.py` is rule based, with no language model in the money path |
| Unclear names and amounts require review before sending. | `app/extraction.py`, `service.edit_entry`, `service.send` |
| Sealed records are append-only and hash-chained (SHA-256). | `service.seal`, database triggers in `app/db.py`, `service.verify` |
| ID numbers, OTPs and account numbers said aloud are never stored. | `service.redact` |
| Amounts are shown to the worker only after she says she can talk freely. | `web/worker.html` |

## Languages

The top-right selector controls the page, name script and readback language. Docker Compose uses the bundled Dragonfly recognizer for the contractor's Hindi, Telugu, English and mixed-language recordings when no Sarvam key is set. If the app is run in browser-only mode, the microphone follows the page language and the typed entry accepts mixed sentences.

The prototype uses five demo names. The contractor can say a name in any supported language or choose it on the draft. SaySlip displays and reads names in the selected language. If an adjustment was spoken but its amount was unclear, check the amount before sending.

The worker chooses Hindi, Telugu or English after answering each call, including when a corrected wage is sent again. The selected language controls the written prompts, audio and microphone. The server synthesizes each complete Hindi prompt as an audio file using eSpeak NG in Docker or the installed Lekha voice on macOS. The call waits for playback to finish before listening. Tap **फिर सुनें** to replay the prompt.

Number words are understood in English, Hindi and Telugu, in Latin and native scripts, including the Hindi wage fractions: *saade saat sau* (750), *dedh hazaar* (1500), *dhai sau* (250), *sawa*, *paune*. See `app/normaliser.py`.

The Telugu and Hindi voice lines in `config/templates.json` and the Telugu number spellings are drafts and should be checked by a native speaker before real use.

## Configuration

All optional. See `.env.example`.

| Variable | Default | Meaning |
|---|---|---|
| `SPEECH_PROVIDER` | `auto` | Uses Sarvam with a key, then the available local recognizer, then browser speech. Set `browser`, `local`, or `sarvam` to choose explicitly. |
| `SARVAM_API_KEY` | not set | Enables Sarvam for speech recognition and playback where configured. |
| `DEMO_ROSTER_ONLY` | `1` | Limit new wage drafts to the demo roster. Set `0` to allow free-form names. |
| `WHISPER_MODEL_PATH` | Docker model or `data/speech/dragonfly.bin` | Overrides the offline model path. Docker Compose supplies both the model and `whisper-cli`. A native install can put both in `data/speech/` and use FFmpeg from `PATH`. |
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

156 tests run with no keys and no network: number parsing (50+ phrases), extraction, reply intents with the zero-false-seal check, the status machine, seal integrity for every field, link expiry, escalation with a moved clock, balance, and the HTTP API.

## Layout

```
app/normaliser.py   spoken amounts to integers
app/extraction.py   wage sentence to rows
app/intents.py      worker reply to yes / no / corrected amount / unclear / silence
app/service.py      status machine, conversation, sealing, disputes, dashboard
app/speech.py       optional server speech adapter (Sarvam)
app/db.py           SQLite schema and demo people
app/main.py         HTTP routes
web/                contractor, worker and builder screens (plain HTML, CSS, JS)
config/templates.json  the lines the worker hears, per language
samples/            evaluation sentences and replies
scripts/eval.py     the evaluation harness
tests/              the test suite
docs/               pitch deck and demo script
```

## Limits of this prototype

- One demo site with two contractors and five selectable demo workers. There is no login; worker links are private random tokens.
- The lightweight Docker image used by the Render blueprint omits the offline model. Set a Sarvam key for mixed-language audio on that deployment.

Offline recognition uses [Dragonfly](https://huggingface.co/balasriharsha/dragonfly), a fine-tuned Whisper model, through [whisper.cpp](https://github.com/ggml-org/whisper.cpp). Its model card credits the training and evaluation datasets and documents language-specific limitations.
- Reply audio is not stored. The seal holds the transcript of what she said.
- Escalation is recorded in the log. No SMS or WhatsApp message is sent yet.

## Team NS

Nanda Kishore Arra · Lokasani Sai Sree
