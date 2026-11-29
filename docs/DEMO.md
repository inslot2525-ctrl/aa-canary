# Demo video (2:30 max)

## Who does what

| Who | Job | Hand over |
|---|---|---|
| **Om** | Records the voice-over (Part 1). Needs only this file and a quiet room, not the stack | 7 audio files, `scene1.wav` to `scene7.wav`, by 12:45 IST |
| **Aditya** | Records the screen (Part 2) on the machine that runs the stack, then edits (Part 3) and uploads (Part 4) | YouTube link (Unlisted), by 13:15 IST |

Both parts can happen at the same time. The screen recording has no talking; the voice is laid over it in editing.

---

## Part 1: Voice-over (Om)

### Setup (5 minutes)

- **Room:** small and soft (curtains, bed, cupboard of clothes). Close windows, turn off fans and AC. No echoey
  bathroom or empty room.
- **Mic:** a headset or earphone mic is fine; a phone also works. Keep it **one hand-width (about 15 cm) from your
  mouth**, slightly to the side so "p" and "b" don't pop. Keep the same distance for every scene.
- **Software, pick one:**
  - **Audacity** (free, Windows/Mac): Project Rate 48000 Hz, mono. Record, then File > Export > Export as WAV.
  - **Phone:** the built-in voice recorder app, highest quality setting. Send the files as **documents**
    (WhatsApp "Document", or Google Drive), never as voice notes, which are heavily compressed.
- **Level check:** say scene 1 once. In Audacity the meter should peak around -12 dB to -6 dB, never touching
  0 dB (red). Play it back with headphones: no hum, no fan, no echo. Fix the room before recording all seven.

### How to read

- One file per scene. Record each scene **2 or 3 times in a row** in the same file, with a 2-second pause
  between takes, and keep the best one (or send all and say which take is best).
- Leave **1 second of silence** at the start and end of each file.
- **Pace:** calm and clear, about 130 words a minute: a little slower than normal conversation. The target
  length for each scene is in the table; within 2 seconds either way is fine.
- **Tone:** a developer explaining a bug they found to a friend. Not a salesperson, not a news reader.
- **Bold** words in the script get a little emphasis. A `/` is a short breath pause.
- Mistake mid-sentence? Pause, then restart the whole sentence. The editor cuts the bad part.

### Say these the same way every time

| Written | Say |
|---|---|
| aa-canary | "A-A canary" (the letters A, A, then "canary") |
| A/A test | "A-A test" |
| Flagsmith | "flag-smith" |
| 99.3% | "ninety-nine point three percent" |
| 99% | "ninety-nine percent" |
| SDK | "S-D-K" |
| GitHub Action | "GitHub Action" |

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

Scene 7's numbers come from `results/holdout-random/analysis.json` (12 of 12 faulty flagged, 0 of 6 clean
flagged). Don't change any number while reading. If a line feels awkward, keep the meaning and the numbers and
tell Aditya what you changed.

### Before sending

1. Listen to every file once with headphones.
2. Name them `scene1.wav` ... `scene7.wav` (`.m4a` from a phone is fine).
3. Send all seven together, with a note like "scene 3: take 2 is best".

**Backup:** `D:\FLAGSHIP\video\voiceover\scene1.wav` to `scene6.wav` on Aditya's machine are computer-voice
versions of scenes 1 to 6. Scene 7 there is the **old** line with the old numbers: don't use it.

---

## Part 2: Screen recording (Aditya)

### Before you start

1. Stack up, and run `python -m canary status` once so you know it answers. Close heavy apps (memory).
2. Log in to the Flagsmith dashboard (http://127.0.0.1:8100) **before** recording.
3. **Privacy:** never open `.env.local` or any key on camera. Use a browser window with no other tabs, no
   bookmarks bar and no signed-in email. Turn on Windows Focus assist (Do not disturb).
4. Browser tabs, in this order:
   1. **Experiment 40** (Experiments, "New checkout button"): shows the 99.3% result used in the README.
   2. **Features**, filtered to `canary_pipeline_trusted`. The toggle shows on/off; clicking the flag shows its
      value (the verdict JSON).
   3. `site/index.html` (the results page), scrolled to the top.
   4. The README on GitHub.
5. Browser zoom 80%, so the Features list fits in the split view.

### OBS setup

**Canvas:** 1920x1080, 30 fps. Output: MKV (remux to MP4 afterwards; MKV survives a crash). Two sources:
*Window Capture* of the browser and *Window Capture* of Windows Terminal. **Mute the mic and desktop audio**: the
voice comes from Om's files.

| OBS scene | Hotkey | Layout | Use for |
|---|---|---|---|
| **A: Dashboard** | F1 | Browser full screen | Scene 1 (experiment 40 at 99.3%), scene 7 (results page, README) |
| **B: Split** | F2 | Browser on the left, 768 px wide (40%); terminal on the right, 1152 px (60%) | Scenes 3, 4 and 5: the flag flips |
| **C: Terminal** | F3 | Terminal full screen | Scene 2 (`verify` lines are long), scene 6 |

- Terminal: Windows Terminal, dark theme, font 18 pt in scene C, at least 20 pt if you can. In scene B it's 1152 px
  wide, about 95 columns; long lines wrap, which is fine.
- **The dashboard doesn't refresh by itself.** Press **F5** in the browser right after the terminal prints
  `trust flag updated`. Hold about 2 seconds on the result so the editor has a clean shot of the toggle.

### Record

1. Start recording in OBS on scene A, experiment 40 tab. Hold 10 seconds on the 99.3%.
2. Switch to scene C and run **`python scripts/demo_video.py --experiment 40`**. It prints a title before each scene
   and saves the take to `results/video-take/` for fact-checking. It takes about 10 minutes, mostly waiting;
   keep recording through it.
3. Follow the shot list below, switching OBS scenes with F1 to F3.
4. After the script ends: scene A, results page. Scroll slowly to **"Randomized blind holdout"** and hold 5
   seconds on "12/12" and "0/6". Then the README on GitHub: hold on the title and the 99.3% figure.
5. Stop recording. If anything went wrong, you can rerun the whole script; each run is self-contained.

### Shot list (follows the titles `demo_video.py` prints)

| Title on screen | Voice-over scene | OBS scene | Do this | Keep in the cut |
|---|---|---|---|---|
| (before the script) | 1 | A | Experiment 40 tab; hover over 99.3% | 99.3% and the 972/1028 split |
| *Demo Shop tests a new checkout button* | 1 | A then C | Switch to C | The title card, briefly |
| *Every check on the experiment's own numbers passes* | 2 | C | Nothing; `verify` runs | The PASS lines and "Winner rule ... met". Caption: "Flagsmith's `srm_p_value` is null on rollout experiments (draft PR #8798), so aa-canary computes its own." |
| *aa-canary: an A/A test...* | 3 | B | Features tab; press **F5** when `trust flag updated` prints | Flag goes **off**, verdict UNTRUSTED (conversion_reconciliation), `canary status` RED |
| *Try to ship the winner* | 4 | B | Click the flag to show its value JSON | `ship` REFUSED next to the off toggle. **The key shot**; hold 3 s |
| *Fix the pipeline. The canary goes green.* | 5 | B | Press **F5** after `trust flag updated` | Flag back **on**, status GREEN |
| *The old experiment still can't ship* | 5 | B | Nothing | REFUSED with "was collecting data while the canary was red ... rerun it", next to the green flag |
| *Rerun it on the fixed pipeline* | 6 | C | Nothing | "Flagsmith chance that treatment wins" near 0.07 (no winner; the exact number varies by run) |
| (after the script) | 7 | A | Results page, holdout section, then README | 12/12 and 0/6, then the README title and figure |

---

## Part 3: Edit (Aditya)

Any editor works: **Clipchamp** (built into Windows 11), **DaVinci Resolve** (free) or **Shotcut** (free).

1. Put Om's seven files on the audio track first, in order, with about 0.5 s between scenes. That sets the
   timing; total should land around 2:05 to 2:20.
2. Cut the screen recording to fit each voice-over scene, using the "Keep in the cut" column.
   - **Cut all waiting** (sending identities, the 5-minute results refresh).
   - Speed the progress lines (`sent 100/400 ...`) up to 4x instead of cutting them, so it's clear real traffic
     was sent.
   - Keep every verdict line and every refusal on screen long enough to read (at least 2 s).
3. **The first 5 seconds decide whether people keep watching.** Open on the 99.3% (scene A, no title card or
   logo first) with the first sentence of the voice-over.
4. Add the PR #8798 caption in scene 2. Optional: burned-in subtitles from the script above (Clipchamp and
   Resolve can auto-generate them; check every number).
5. Audio: normalise the voice to about -16 LUFS (or peak -1 dB). No music, or very quiet music under -30 dB.
6. Export: **1080p, 30 fps, H.264 MP4, under 2:30.** Watch it once end to end before uploading.
7. **For the README:** export the *Try to ship the winner* shot (about 6 s, split view, flag off plus REFUSED) as
   a GIF under 5 MB, and add it under the README title.

## Part 4: Upload (Aditya)

- YouTube, **Unlisted**. Title: *A button that does nothing won 99.3% in Flagsmith (aa-canary)*.
- Description: the repo link first, then one line: "A/A canary for Flagsmith experiments. All traffic is
  synthetic and labelled."
- Thumbnail: a frame of the split view with the flag off and REFUSED, or `docs/fake-win.svg`.
- Open the link in a logged-out (incognito) window and check it plays in 1080p.
- Put the link in the README under the title and in the submission form.

## Rules for the video

- Every number on screen or in the voice-over must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves". Never "first"
  or "only".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Don't mention the teammate-written holdout (it never ran). The only holdout in the video is the randomized one.
