# Sayslip audit: prototype to launch-ready SaaS

Written on 8 December 2026 against `main` at `13d9c08`. Step 1 of the launch plan: read-only, nothing changed except this file.

**In one paragraph.** The core loop works and is well tested: a contractor dictates wages in Hindi, Telugu, English or a mix, workers hear and confirm them on a private link, and confirmed lines are sealed in a hash chain. What exists is a single-site demo. There are no user accounts, so anyone who can reach the server can read, change, export or delete every wage record. There is no billing, email or notification, no CI, no monitoring and no legal pages. Hosting on the free Render plan would lose all data on each deploy. One confirmed data-integrity bug needs fixing before anything else is built on it.

---

## 1. Stack, structure, running it

| Layer | What it uses |
|---|---|
| Backend | Python 3.12, FastAPI 0.115, Uvicorn, one process (`app/serve.py` serves HTTP on 8000 and self-signed HTTPS on 8443) |
| Database | SQLite through the standard `sqlite3` module, one shared connection guarded by a lock (`app/db.py`) |
| Frontend | Plain HTML, CSS and ES-module JavaScript, no build step (`web/`). Page scripts are inline in each HTML file. |
| Speech in | Chrome's Web Speech API; or an offline Whisper model ("Dragonfly", about 547 MiB) through `whisper-cli` in Docker; or Sarvam (cloud, needs a key) |
| Speech out | Browser voices; eSpeak NG or macOS `say` for Hindi; Sarvam optional |
| Wage understanding | Hand-written rules, no language model (`app/normaliser.py`, `app/extraction.py`, `app/intents.py`) |
| Packaging | Multi-stage `Dockerfile`, `docker-compose.yml`, `render.yaml` (Render free plan) |
| Tests | pytest, 332 tests, plus an evaluation harness (`scripts/eval.py` writes `docs/eval.md`) |

```
app/main.py          HTTP routes, request models, CSV export, QR codes
app/service.py       status machine, worker conversation, sealing, disputes, dashboard
app/extraction.py    wage sentence to rows; name matching (including by sound)
app/normaliser.py    spoken numbers in three languages and scripts
app/intents.py       worker reply to yes / no / corrected amount / unclear
app/db.py            schema, triggers, demo seed data
app/speech.py        speech provider routing; Sarvam adapter
app/local_speech.py  offline recognizer and Hindi synthesis
app/names.py         name display in three scripts
app/serve.py         starts HTTP and HTTPS
web/                 index, contractor, worker, builder pages; voice.js; i18n.js; app.css
config/              worker voice lines per language; demo roster
samples/, scripts/   evaluation data and harness
tests/               unit and API tests
docs/                pitch deck, demo script, evaluation, finale runbook, mic test sheet
```

**Run it.** `docker compose up --build`, then open `http://localhost:8000`. Without Docker: `pip install -r requirements-dev.txt`, `python -m app.serve` (or `make dev`). Tests: `make test`. Evaluation: `make eval`. No key or `.env` is needed.

---

## 2. What works, what is mocked or hardcoded, what is broken

### Works (verified by tests and a three-language browser run)
- Dictation to draft rows, including mixed-language sentences and one to three workers. 50 mixed-language sentences, 15 held-out sentences and 40 worker replies pass.
- Review, edit and send, with flags for unclear rows, duplicates and adjustments larger than the wage.
- The worker call: consent, wage question, yes / no / corrected amount, say-back above ₹1,000, three-strike follow-up, balance question.
- Disputes, correction and resend; escalation into the builder view; sealing with an append-only SHA-256 chain enforced by database triggers; verification.
- Three-language interface; QR, WhatsApp and copy sharing; CSV export of the register.

### Mocked or hardcoded

| Item | Where | Why it matters for SaaS |
|---|---|---|
| Two contractors ("Raju Mestri", "Salim Thekedar") and one site, seeded on every start | `app/db.py` `CONTRACTORS` | There is no way to sign up or add a contractor, builder or site. |
| Five demo workers, and new names refused while `DEMO_ROSTER_ONLY=1` (the default) | `config/demo-workers.json`, `app/db.py` | A real contractor cannot add their own workers. |
| "Who am I" is a dropdown; the API defaults to `contractor_id=1` | `web/contractor.html`, `app/main.py` | Anyone can act as any contractor. |
| Escalation is "logged only, no message sent" and runs only when someone calls `POST /api/jobs/escalate` | `service.escalate` | Nothing runs on a schedule and nobody is told. |
| Wage links are shared by hand (QR, WhatsApp, copy) | `web/contractor.html` | No SMS, WhatsApp API or phone call delivery. |
| Self-signed HTTPS certificate on port 8443 | `app/serve.py` | Fine for a demo, unusable for customers. |
| Hindi and Telugu prompts and labels | `config/templates.json`, `web/i18n.js` | Drafts; not reviewed by native speakers. |
| Sarvam adapter | `app/speech.py` | Written from documentation, never run against the live service. |

### Broken or wrong today

1. **Concurrent confirmations break the seal chain (confirmed).** `service.seal` reads the last seal hash and inserts the next one without a transaction around the pair. Requests run on a thread pool, so two workers confirming at the same moment both chain to the same previous seal. I reproduced it: five simultaneous confirmations gave `verify()` → three "chain is broken" errors. The builder's proof feature then reports tampering that never happened. `service.reply` as a whole is not transactional either.
2. **Wage days are dated in UTC.** `capture` uses `db.now().date()` in UTC. Anything recorded in India between midnight and 05:30 IST lands on the previous day, which also defeats the "one wage line per worker per day" rule.
3. **Data is lost on the Render deploy.** `render.yaml` uses the free plan with no persistent disk. The SQLite file is wiped on every deploy and restart.
4. **The offline recognizer is slow on ordinary laptops.** On the owner's MacBook Air it did not return in reasonable time. The page now falls back to the browser recognizer after 30 seconds, but mixed-language accuracy then drops. Real accuracy with real voices has never been measured.
5. **The recognizer prompt (`--prompt` with worker names) is untested** against the real `whisper-cli` build. It is the right fix for misheard names, but unverified.

---

## 3. Missing for a real SaaS

| Area | Today | What launch needs |
|---|---|---|
| **Authentication** | None | Phone-number OTP login for contractors and builders (they use phones, many have no email). Workers keep link-based access, tied to their phone number. |
| **Multi-user data isolation** | None. `workers` is a global table; `contractors` has no owner; every query trusts the `contractor_id` the browser sends. | An organisation (builder) → sites → contractors → workers model, and every query scoped to the signed-in user's organisation. |
| **Roles** | Implied by which page you open | Builder admin, contractor, worker; per-role permissions enforced on the server. |
| **Worker management** | Demo roster only | Add, edit and deactivate workers with name, phone number and preferred language, per contractor. |
| **Billing** | None | Plans and payments. In India: Razorpay (UPI, cards), GST invoices. Who pays (builder per site or per worker? contractor?) is an open business question. |
| **Email and notifications** | None | SMS or WhatsApp to send wage calls and OTPs (most valuable channel for this user base); email for builders (invoices, weekly report, escalations). |
| **Scheduled jobs** | None | Escalation after 48 hours, link expiry reminders, daily summaries. |
| **Error handling** | Business errors are clear (`RuleError` → 4xx with a message). Unexpected errors return a bare 500; pages show "Something went wrong". | Error IDs in responses, a global handler, and error tracking. |
| **Logging** | Uvicorn access log (polling filtered) and a few `print` lines | Structured JSON logs with request IDs; an audit trail is already stored in `audit_log`. |
| **Tests** | 332 backend tests, evaluation harness | CI on every push; browser tests for the four pages (currently only run ad hoc); tests for auth and isolation. |
| **Deployment** | Docker Compose; Render free plan | A managed host with a persistent disk or managed Postgres, real HTTPS on a domain, backups, staging. |
| **Monitoring** | `/api/health` only | Uptime checks, error tracking, basic product metrics. |
| **Legal pages** | None | Terms, Privacy Policy, and consent text that meets India's Digital Personal Data Protection Act, 2023. Sayslip processes names, phone numbers, wages and voice. |
| **Account lifecycle** | None | Data export and deletion per organisation; retention rules for voice and transcripts. |

---

## 4. Security risks

No secrets are committed: the only key-like value in the whole git history is the placeholder `your-sarvam-key-here`, which the code treats as unset. The risks are about access:

| Risk | Severity | Detail |
|---|---|---|
| No authentication or authorization on any endpoint | **Critical** | Anyone who reaches the server can list every contractor's entries (`GET /api/entries?contractor_id=N`), edit, send or delete them, read every worker's balance (`GET /api/balance/{id}`), and download the full register with names, wages and replies (`GET /api/export.csv`). |
| `POST /api/demo/reset` deletes all wage data, unauthenticated | **Critical** | One request wipes the database. Must not exist in production. |
| Worker link tokens are exposed to anyone | **High** | Tokens (96 bits, expire in 24 hours; good on their own) are returned by `GET /api/entries`, so anyone listing entries can answer for a worker and seal a wage. |
| Sealed records can be deleted with their entry | **Medium** | The delete trigger allows removing a seal if its entry row is gone. Only drafts can be deleted through the API, so not reachable today; tighten when adding admin tools. |
| No rate limits | **High** once public | `/api/stt` runs a CPU-heavy recognizer per request (denial of service); `/api/tts` and `/api/stt` spend Sarvam credit when a key is set; link tokens can be guessed at no cost (impractical at 96 bits, but should be throttled anyway). |
| No security headers | **Medium** | No Content-Security-Policy, `X-Frame-Options` or `Referrer-Policy`. Worker links in URLs can leak through the `Referer` header. |
| Input validation | **Good** | Pydantic models, amount limits, text length limits, whole-rupee check, language allow-lists, CSV formula neutralising, HTML escaping in pages, identifier redaction in transcripts. Keep this standard when adding endpoints. |
| Personal data in logs and storage | **Medium** | Transcripts are redacted for ID and OTP patterns, but stored indefinitely; the audit log stores full replies. No retention policy. |
| Self-signed TLS and `0.0.0.0` binding | Demo-only | Replace with real TLS at the host. |

---

## 5. Tech debt

### Will hurt in the next three months
1. **No tenant model.** Every table and query has to change once organisations and users exist. This is the foundation for auth, billing and isolation, so do it first and once.
2. **SQLite with one global connection.** Fine for a single small server, but it blocks horizontal scaling, makes the seal race above easy to hit, and needs a persistent disk. Migrations are ad hoc (`ALTER TABLE` in `db.conn()`). Introduce a migration step now; move to Postgres when there is more than one server, or at launch if the host makes that simpler.
3. **Seal chaining outside a transaction.** Must be fixed before real money records exist.
4. **Business rules that trust the client.** `contractor_id` and `worker_id` come from the browser. Authorization belongs in the service layer.
5. **Inline page scripts.** `web/contractor.html` holds about 300 lines of JavaScript inline. Adding login, worker management and settings this way will get unmanageable. Move the scripts into modules; a framework is not required.
6. **No CI.** 332 tests only help if they run on every push.
7. **Speech depends on the laptop.** The offline model is too slow on the owner's laptop and adds 547 MiB to the image. For a hosted SaaS, a cloud recognizer (Sarvam) is the realistic default, with the offline model optional.

### Safe to ignore for now
- The rule-based parser's complexity. It is heavily tested, and replacing it would risk the zero-false-seal property.
- Hand-written i18n arrays in `web/i18n.js`. Awkward but fine for three languages.
- No frontend framework or bundler.
- The pitch deck and hackathon docs in `docs/`. Keep them; they don't affect the product.
- The Render "lightweight image" path and the Hindi voice via macOS `say`.

---

## 6. Open questions for you

1. **Who is the paying customer?** The builder (per site or per worker per month), the contractor, or both? This decides the plan model.
2. **Who signs up first?** I assume a builder creates the organisation and invites contractors, and contractors add their workers. Correct?
3. **Delivery channel for wage calls.** WhatsApp Business API (needs Meta business verification), SMS (needs DLT registration in India), or automated phone calls (IVR)? Each needs an account only you can open.
4. **Hosting region.** Keeping data in India (for example AWS Mumbai) helps with customer trust and DPDP expectations. Any preference or existing cloud account?
5. **Domain name** for the product, and a support email address.
6. **Recognizer for production.** Sarvam (paid, cloud, best for mixed Indian languages) or something else? I need a key to test it for real.
7. **Timeline.** Is there a launch date after the 13 December finale? The finale build should stay stable until then.

**Recommendation on question 7:** don't start the SaaS refactor until after 13 December. The auth and tenant changes touch every page and endpoint, and the finale demo depends on today's working build. Fixing bugs 1 and 2 above is safe to do now.
