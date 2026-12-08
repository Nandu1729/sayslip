# Finale runbook (in person, 13 December)

The hackathon page says shortlisted teams build and demo in person in front of Wispr leadership, AI founders and investors. This page is the checklist for that day. Nothing here needs an API key.

## Recommended setup: no Docker, Chrome speech, public link

This gives the best microphone and a QR code that opens on any phone. It needs internet at the venue (a phone hotspot is enough).

```bash
brew install cloudflared
```

```bash
scripts/run-mac.sh --tunnel
```

The script prints a `https://….trycloudflare.com` address. Open `http://localhost:8000/contractor` on the Mac in Chrome. QR codes and worker links point to the public address. Keep the page language on **English** and say: “Lakshmi ki six hundred, advance ek sau. Ramesh ko saat sau. Mary twelve hundred.” For a Hindi-only sentence, switch the page to **हिन्दी**.

**Sarvam (better for mixed Hindi, Telugu and English).** Put the key in a file named `.env` in the `sayslip` folder, never in `.env.example`, which is shared on GitHub:

```bash
echo "SARVAM_API_KEY=paste-your-key-here" >> .env
```

The script then prints `Speech: Sarvam`. `.env` is in `.gitignore`, so it is never committed.

The tunnel address changes each time the script starts, so start it once before going on stage and leave it running. Docker below stays as the offline backup: it needs no internet but listens more slowly.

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

3. Open [localhost:8000](http://localhost:8000). On the home page, open **Demo tools**, tap **Reset demo data** and type `RESET`. Then tap **Add sample past days** so each worker has a wage history to show.

   Reset keeps a backup copy first. If you reset by mistake, put the last copy back:

   ```bash
   docker compose exec sayslip python -m app.backup restore
   ```

   To see all saved copies:

   ```bash
   docker compose exec sayslip python -m app.backup list
   ```

   To lock reset completely during the demo, start it with `ALLOW_DEMO_RESET=0 docker compose up`.
4. Charge the laptop and both phones. Bring a wired headset or a small speaker: the room will be loud, and the recognizer hears a close microphone far better.
5. Keep the submitted video downloaded on the laptop as a backup.

## Showing it on two phones

A phone's browser only allows the microphone on an HTTPS address. Docker Compose now serves the app on HTTPS too, on port 8443, with its own certificate.

1. Put the laptop and the phone on the same Wi-Fi. If the venue Wi-Fi blocks devices from seeing each other, turn on the phone's hotspot and join it from the laptop.
2. Find the laptop's address:

   ```bash
   ipconfig getifaddr en0
   ```

3. On the laptop, open `https://<that address>:8443/contractor` in Chrome. Chrome warns that the connection is not private: choose **Advanced**, then **Proceed**.
4. Send a wage call and tap **Show QR**. The QR code now points at the HTTPS address.
5. Scan it with the phone and accept the same warning once. The worker's call opens with the microphone available. The reply buttons work even without the microphone.

If the phone cannot open the `:8443` address (venue Wi-Fi often keeps devices apart, or the Mac firewall blocks it), use `scripts/run-mac.sh --tunnel` from the recommended setup instead. Its public address works from any network with no certificate warning.

**If the network fails,** put the contractor window and the worker window side by side on `localhost:8000`. Everything works offline once the image is built.

## The three-minute demo

Follow [demo-script.md](demo-script.md). The final order:

1. Contractor dictates three workers in mixed Hindi, Telugu and English. Show the live transcript and the draft rows.
2. Send. Show the QR code on Ramesh's row. A judge scans it on their own phone and becomes the worker.
3. The judge chooses a language, says "haan" to hear the wage, then says "nahi, aath sau". The dispute appears on the contractor screen within a few seconds.
4. Contractor taps **Change to ₹800 and read again**, then **Show QR** again: the fix goes out as a new link and the old one closes. The judge scans it and says yes. The line seals, and the judge's phone shows **Your wage days**: past sealed days, the fixed dispute and the balance.
5. Builder screen: counts by contractor, **Verify all seals**, **Download register**.

If the network or microphone fails, switch to the one-minute backup in [demo-script.md](demo-script.md#one-minute-backup-network-or-microphone-fails) without apologising for long.

## If something goes wrong

| Problem | What to do |
|---|---|
| Microphone button says speech is unavailable | Check the address is `localhost` or HTTPS, and that Chrome has microphone permission. |
| The microphone stays on “Transcribing…” | The offline recognizer is slow on this computer. Docker Desktop, Settings, Resources: give it at least 4 CPUs and 6 GB of memory, then restart. `docker compose logs` prints how long each recording took. After 30 seconds the page uses the browser’s own text instead, and later recordings use the browser recognizer in the page language. |
| The microphone mishears names or amounts | Under the mic, **Recognizer** decides who listens. The default, **Offline and Chrome, keep the better one**, sends the recording to the offline recognizer and also keeps what Chrome heard, then uses whichever text gives complete wage rows. The other version appears under the rows with **Use this instead**. If the venue internet works, **Chrome only** is the fastest and usually the most accurate for Hindi-English; speak in the page language (English page for Hinglish, Hindi page for Hindi). **Offline only** needs no internet. Speak one worker at a time with a short pause: “Lakshmi, six hundred, advance one hundred. Ramesh, seven hundred.” |
| The room is too loud for recognition | Use the headset. If it still mishears, correct the draft row by hand: that is the product working as designed. Sample sentences and typed entry are under **No microphone?** |
| The phone cannot open the link | Open the contractor page at `https://<laptop address>:8443` and show the QR again. Check both are on the same Wi-Fi, or use the phone hotspot. |
| Hindi or Telugu audio does not play on a phone | Tap **Play again**. The written prompt and reply buttons still work. |
| A worker link says it has expired | Links last 24 hours. Tap **Read again to …** on the contractor screen for a fresh one. |
| The ledger has old rows | Home page, **Demo tools**, **Reset demo data**, type `RESET`. Then **Add sample past days**. |
| Data was reset by mistake | `docker compose exec sayslip python -m app.backup restore` puts back the copy taken just before the reset. |
| The worker page shows no wage history | Tap **Add sample past days** on the home page before the demo. History appears once the call is finished. |

## Questions judges are likely to ask

- **Why no language model?** Money. Every rupee on a row is a number that was spoken, so nothing can be invented. Uncertain rows are flagged and cannot be sent.
- **How do you know it works?** `python scripts/eval.py` writes [eval.md](eval.md): tuned and held-out wage sentences, 40 worker replies, and zero sealed lines without a clear yes.
- **What stops the contractor changing a sealed wage?** Seals are append-only, chained with SHA-256, and the database refuses edits. The builder can re-verify at any time.
- **What about a worker who is pressured?** Amounts are read only after she says she can talk freely, and wages above ₹1,000 must be said back by her.
- **Who pays?** A proposal, to be tested in the pilot: the builder pays a flat fee per site (₹2,999 a month up to 100 workers); contractors and workers use it free. See the pitch deck.
- **What about contractors who do not use apps?** Planned: they send a WhatsApp voice note, and workers without smartphones get an automatic phone call. Today the call opens from a link, QR code or WhatsApp share.
- **What if someone lies on purpose?** A worker disputes by voice and her amount is stored; unfixed disputes go to the builder after 48 hours; sealed lines cannot be edited without Verify catching it. Planned: stored reply audio, each worker's agreed rate, and random check calls.
- **What happens when many workers confirm at once?** Each reply and seal runs in one database transaction, and a test confirms 16 workers at the same moment and then passes Verify.
- **What is not built yet?** Login, automatic phone or WhatsApp delivery, stored reply audio, and field testing with real workers. Hindi and Telugu lines still need a native review. The post-finale roadmap: phone number login with a one-time code, workers with phone numbers, **Request a call**, and paid subscriptions.
