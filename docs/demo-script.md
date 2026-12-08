# Finale demo script (13 December, live, about 3 minutes)

Two people: **Speaker** talks to the judges, **Driver** works the laptop. One judge becomes the worker on their own phone.

## Before you go on stage

- `scripts/run-mac.sh --tunnel` is running (see the runbook), and the contractor page is open at `http://localhost:8000/contractor` in Chrome. QR codes point to the public tunnel address. Backup: `docker compose up` with the contractor page at `https://<laptop address>:8443/contractor`.
- Home page, **Demo tools**: **Reset demo data** (type `RESET`), then **Add sample past days**. The ledger now holds six confirmed past days for each demo worker and nothing for today.
- A second tab is open on the builder page. The microphone has been tested once in this room with the headset.
- Phone hotspot is on in case the venue Wi-Fi keeps devices apart.

## Main version

| Step | On screen | Say or do |
|---|---|---|
| 1. The problem (0:00–0:20) | Home page | “A worker on a construction site has no copy of what her contractor wrote in the wage register. If an advance is disputed, it is her word against his. Sayslip gives her a receipt she can hear and confirm, in her language.” |
| 2. Dictate (0:20–0:55) | Contractor. Tap the mic. | Say **“Lakshmi ki six hundred, advance ek sau. Ramesh ko saat sau. Mary twelve hundred.”** (With Docker’s offline recognizer you can mix in Telugu: “Ramesh ku yedu vandalu”.) Wait for the live text, stop. Point at three draft rows: Lakshmi ₹600 with ₹100 advance, Ramesh ₹700, Mary ₹1,200. “Hindi and English in one sentence. Every rupee on a row was spoken; nothing is guessed.” If a row is flagged, tap **Confirm name and wage**. |
| 3. Send and QR (0:55–1:10) | Tap **Send wage calls (3)**. On Ramesh’s row tap **Show QR**. | Hand the laptop screen to a judge: “You are Ramesh. Scan this.” The judge’s phone opens the wage call over HTTPS (with the Docker backup, it accepts a certificate warning once). |
| 4. Judge disputes (1:10–1:40) | Judge’s phone | Judge taps **Answer**, chooses **हिन्दी** (or English), says **“haan”** to hear the wage, hears ₹700, then says **“nahi, aath sau”**. If the room is loud, the judge taps the reply buttons instead (**yes**, then **no, 800**). The contractor screen shows the dispute with Ramesh’s claimed ₹800 within a few seconds. |
| 5. Fix (1:40–1:55) | Contractor, **Needs fixing** | Tap **Change to ₹800 and read again**, then **Show QR** on Ramesh’s row again. “The contractor fixes it, and a new call goes to the worker. The old link is closed. Nothing is sealed until he agrees.” |
| 6. Seal (1:55–2:15) | Judge’s phone | The judge scans the new QR, taps **Answer**, says **“haan”** to hear the wage, hears ₹800 and says **“haan”** again (or taps **yes** twice). The line seals. Scroll down on the judge’s phone: **Your wage days** lists the past sealed days, the dispute just fixed, and what is still owed, with **Hear it**. |
| 7. Builder (2:15–2:45) | Builder tab | Show counts by contractor. Tap **Verify all seals**: “Every confirmed wage is chained with SHA-256. If anyone edits a sealed wage, this check fails.” Tap **Download register**: “The spreadsheet a labour inspector asks for.” |
| 8. Close (2:45–3:00) | Builder tab | “No app for the worker, no keys, works offline. Next: WhatsApp voice notes for contractors and automatic phone calls for workers without smartphones.” |

Lakshmi and Mary can stay unanswered: their rows show **Waiting**, which is honest.

## One-minute backup (network or microphone fails)

Use this the moment the QR does not open or the microphone does not respond. Everything runs on the laptop with no network.

1. Open `http://localhost:8000/contractor` in a Chrome window on the left half of the screen. The worker call will open in a second window on the right.
2. Contractor: open **No microphone?** and tap the first sample sentence (or type `Ramesh 700`). The rows appear as they would from speech. (0:00–0:15)
3. Tap **Send wage calls**, then **Open Ramesh’s phone** and drag that tab to the right half. Tap **Answer**, choose a language, and use the reply buttons: **yes**, then **no, 800**. (0:15–0:35)
4. Contractor: **Change to ₹800 and read again**, then **Open Ramesh’s phone** again. Worker window: **Answer**, **yes**, **yes**. The line seals and the wage history appears. (0:35–0:50)
5. Builder: **Verify all seals**, **Download register**. (0:50–1:00)

Say: “The room’s network is down, so I am playing both sides on the laptop. It is the same flow, and the recognizer runs offline.”

If the laptop itself fails, play the submitted video, which is saved on the laptop and on a phone.
