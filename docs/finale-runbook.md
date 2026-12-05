# Finale runbook (Round 3, in person, 13 December)

The hackathon page says shortlisted teams build and demo in person in front of Wispr leadership, AI founders and investors. This page is the checklist for that day. Nothing here needs an API key.

## The day before

1. Pull the latest code and build the image at home, on good internet. The first build downloads a recognition model of about 547 MiB and compiles the recognizer, so do not leave it for the venue Wi-Fi.

   ```bash
   git pull
   ```

   ```bash
   docker compose build
   ```

2. Start the app and run the whole loop once with the real microphone in Chrome.

   ```bash
   docker compose up
   ```

3. Open [localhost:8000](http://localhost:8000). On the home page, use **Reset demo data** so the ledger starts empty.
4. Charge the laptop and both phones. Bring a wired headset or a small speaker: the room will be loud, and the recognizer hears a close microphone far better.
5. Keep the submitted video downloaded on the laptop as a backup.

## Showing it on two phones

A phone's browser only allows the microphone on an HTTPS address, so `http://192.168.x.x:8000` will open the pages but not the microphone. Use one of these.

**Option A: a tunnel from the laptop (recommended).** Install `cloudflared`, then run:

```bash
cloudflared tunnel --url http://localhost:8000
```

It prints an `https://….trycloudflare.com` address. Restart the app with that address so worker links and QR codes use it:

```bash
PUBLIC_URL=https://your-address.trycloudflare.com docker compose up
```

Open the contractor page on the laptop, send a wage call, tap **Show QR**, and scan the code with the second phone. The worker's call opens there with the microphone available.

**Option B: the hosted link.** Deploy with `render.yaml` and open the hosted address on both devices. The hosted image leaves out the offline model, so mixed-language dictation there needs a Sarvam key. The page language microphone, the sample sentences and typed entry work without one.

**Option C: one laptop, two windows.** If the network fails, put the contractor window and the worker window side by side on `localhost:8000`. Everything works offline once the image is built.

## The three-minute demo

Follow [demo-script.md](demo-script.md). The order that lands best in a room:

1. Contractor dictates three workers in mixed Hindi, Telugu and English. Show the live transcript and the draft rows.
2. Send. Show the QR code. A judge scans it and becomes the worker.
3. The judge chooses a language, says yes to hear the wage, then says "no, eight hundred". The dispute appears on the contractor screen within three seconds.
4. Contractor taps **Change to ₹800 and read again**. The judge confirms. The line seals.
5. Builder screen: counts by contractor, **Verify all seals**, **Download register**.

## If something goes wrong

| Problem | What to do |
|---|---|
| Microphone button says speech is unavailable | Check the address is `localhost` or HTTPS, and that Chrome has microphone permission. |
| The microphone stays on “Transcribing…” | The offline recognizer is slow on this computer. Docker Desktop, Settings, Resources: give it at least 4 CPUs and 6 GB of memory, then restart. `docker compose logs` prints how long each recording took. After 30 seconds the page uses the browser’s own text instead, and later recordings use the browser recognizer in the page language. |
| The room is too loud for recognition | Use the headset. If it still mishears, correct the draft row by hand: that is the product working as designed. Sample sentences and typed entry are under **No microphone?** |
| The phone cannot open the link | The QR dialog warns when the address is `localhost`. Set `PUBLIC_URL` to the tunnel address, or use Option C. |
| Hindi or Telugu audio does not play on a phone | Tap **Play again**. The written prompt and reply buttons still work. |
| A worker link says it has expired | Links last 24 hours. Tap **Read again to …** on the contractor screen for a fresh one. |
| The ledger has old rows | Home page, **Reset demo data**. |

## Questions judges are likely to ask

- **Why no language model?** Money. Every rupee on a row is a number that was spoken, so nothing can be invented. Uncertain rows are flagged and cannot be sent.
- **How do you know it works?** `python scripts/eval.py` writes [eval.md](eval.md): tuned and held-out wage sentences, 40 worker replies, and zero sealed lines without a clear yes.
- **What stops the contractor changing a sealed wage?** Seals are append-only, chained with SHA-256, and the database refuses edits. The builder can re-verify at any time.
- **What about a worker who is pressured?** Amounts are read only after she says she can talk freely, and wages above ₹1,000 must be said back by her.
- **What is not built yet?** Login, automatic phone or WhatsApp delivery, stored reply audio, and field testing with real workers. Hindi and Telugu lines still need a native review.
