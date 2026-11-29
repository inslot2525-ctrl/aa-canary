# Demo video (2:30 max)

| Who | Job | Deadline (IST) |
|---|---|---|
| **Om** | **Voice-over only** (this page). No setup, no stack, no recording software beyond a mic | Send 7 audio files to Aditya by **14:00** |
| Claude (on Aditya's machine) | Screen footage from a real run of `scripts/demo_video.py --experiment 40`, edit, and the final render with Om's audio | Preview before Om's files arrive; final render within 30 minutes of receiving them |
| Aditya | Upload to YouTube (Unlisted), README link, submit | After the final render |

---

## Voice-over (Om)

### Setup (5 minutes)

- **Room:** small and soft (curtains, bed, cupboard of clothes). Close windows, turn off fans and AC. No echoey
  bathroom or empty room.
- **Mic:** a headset or earphone mic is fine; a phone also works. Keep it **one hand-width (about 15 cm) from your
  mouth**, slightly to the side so "p" and "b" don't pop. Keep the same distance for every scene.
- **Software, pick one:**
  - **Audacity** (free, Windows/Mac): Project Rate 48000 Hz, mono. Record, then File > Export > Export as WAV.
  - **Phone:** the built-in voice recorder app, highest quality setting.
- **Level check:** say scene 1 once. In Audacity the meter should peak around -12 dB to -6 dB, never touching
  0 dB (red). Play it back with headphones: no hum, no fan, no echo. Fix the room before recording all seven.

### How to read

- **One file per scene**, named `scene1.wav` ... `scene7.wav` (`.m4a` from a phone is fine).
- Record each scene **2 or 3 times** in the same file, with a 2-second pause between takes. Say which take is
  best when you send it (or trim to the best take yourself).
- Leave **1 second of silence** at the start and end of each file.
- **Pace:** calm and clear, about 130 words a minute: a little slower than normal conversation. Each scene has a
  target length; within 2 seconds either way is fine. The video is cut to fit your audio, so don't rush.
- **Tone:** a developer explaining a bug they found to a friend. Not a salesperson, not a news reader.
- **Bold** words get a little emphasis. A `/` is a short breath pause.
- Mistake mid-sentence? Pause, then restart the whole sentence. Keep going; the bad part gets cut.

### Say these the same way every time

| Written | Say |
|---|---|
| aa-canary | "A-A canary" (the letters A, A, then "canary") |
| A/A test | "A-A test" |
| Flagsmith | "flag-smith" |
| 99.3% | "ninety-nine point three percent" |
| 99% | "ninety-nine percent" |
| SDK | "S-D-K" |

### Script (270 words, about 2:05 when read)

| # | Target length | Say |
|---|---|---|
| 1 | 22 s | "This checkout button does **nothing**. / Flagsmith says it has a **ninety-nine point three percent** chance to win. / Both versions convert at the same true rate, the split is healthy, and there's plenty of data. / So where did the winner come from? / This is self-hosted Flagsmith, and all traffic here is synthetic and labelled." |
| 2 | 16 s | "Every check that reads the experiment's **own** numbers passes. / The traffic split is fine, and even Flagsmith's own rule for calling a winner is met. / A gate that only looks at these numbers would **ship it**." |
| 3 | 24 s | "A-A canary is a permanent A-A test that runs through the same pipeline as your real experiments. / It sends known users through the Flagsmith S-D-K, keeps a **ledger** of what it sent, and checks what Flagsmith counted. / Conversions are going missing on one side: the app sent more than Flagsmith counted. / Verdict: **untrusted**." |
| 4 | 13 s | "The verdict lives in a Flagsmith flag, so any deploy script or our GitHub Action can read it. / We try to ship the winner, / and the gate **refuses**." |
| 5 | 16 s | "Fix the pipeline and the canary turns **green**. / But the old experiment **still** can't ship: it was collecting data while the pipeline was broken. / That data is damaged, so the experiment has to be rerun." |
| 6 | 10 s | "Rerun on the fixed pipeline, the same button shows **no winner**. / The ninety-nine percent came from the pipeline, / not the button." |
| 7 | 23 s | "Then a **blind** test: we locked the code, and public randomness picked the faults afterwards. / Twelve faulty runs, **all twelve caught**, and no false alarms in six clean ones. / It's a small sample, and every number is in the repo. / A-A canary: / don't ship a winner your pipeline made up." |

Don't change any number. If a line feels awkward to say, keep the meaning and the numbers, and tell Aditya what
you changed. Numbers come from `results/demo/` (99.3%) and `results/holdout-random/analysis.json` (12 of 12,
0 of 6).

### Send

1. Listen to all seven files once with headphones.
2. Send all seven together to Aditya **as files** (Google Drive, or WhatsApp "Document"), never as WhatsApp
   voice notes, which are heavily compressed. Add a note like "scene 3: take 2 is best".

---

## What's on screen during each scene (for reference)

| # | On screen |
|---|---|
| 1 | Flagsmith dashboard: experiment 40, "New checkout button", 99.3% chance to win |
| 2 | Terminal: `canary verify` passes every check on the experiment's own numbers, "Winner rule ... met". Caption: Flagsmith's `srm_p_value` is null on rollout experiments (draft PR #8798), so aa-canary computes its own |
| 3 | Terminal and dashboard side by side: an A/A window, conversions sent vs counted, verdict UNTRUSTED, the trust flag turns off |
| 4 | `canary ship` REFUSED next to the flag that's off |
| 5 | Pipeline fixed: verdict TRUSTED, flag back on; `ship` still REFUSED (data collected while red) |
| 6 | The rerun on the fixed pipeline: no winner |
| 7 | Results page: the randomized blind holdout, 12/12 and 0/6 |

## Rules for the video

- Every number on screen or in the voice-over must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves". Never "first"
  or "only".
- Credit Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Don't mention the teammate-written holdout (it never ran). The only holdout in the video is the randomized one.
- Upload as Unlisted, 1080p, and check playback while logged out.
