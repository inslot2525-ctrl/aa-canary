# Demo video (2:30 max)

**Om does the whole video: setup, screen recording, voice-over, editing and upload.** Aditya submits once the link
is ready. Work through the parts in order; each one ends with a check.

| Part | What | Target (IST) |
|---|---|---|
| 0 | Set up the stack on your machine | done by 12:45 |
| 1 | Screen recording (one run of `demo_video.py`, about 10 minutes) | done by 13:30 |
| 2 | Voice-over (7 short audio files) | done by 14:00 |
| 3 | Edit | done by 14:45 |
| 4 | Upload, push the take file, send the link to Aditya | done by 15:00 |

The hard deadline is 20:00, but submit as early as possible. If you're stuck for more than 15 minutes on any
step, message Aditya.

Record the screen **before** the voice-over: two numbers in the script (scenes 1 and 6) come from your own run.

---

## Part 0: Set up your machine (about 15 minutes)

You need Docker Desktop (running), Python 3.10+, about 4 GB of free RAM, OBS Studio, and a video editor (Part 3).
Close Chrome tabs and other heavy apps first.

**If you already set up the stack on Friday:**

```bash
cd aa-canary
git pull
docker compose --env-file .env.stack up -d --wait
.venv\Scripts\python -m canary status
```

**If not (fresh setup):**

```bash
git clone https://github.com/inslot2525-ctrl/aa-canary && cd aa-canary
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
git config core.hooksPath .githooks                 # secret scan before every commit
.venv\Scripts\python -m unittest discover -s tests  # all should pass
.venv\Scripts\python scripts/make_env.py            # .env.stack (random secrets, never commit)
docker compose --env-file .env.stack up -d --wait   # Flagsmith 2.294.0 on :8100
.venv\Scripts\python scripts/bootstrap.py           # .env.local (admin key + dashboard login, never commit)
.venv\Scripts\python -m canary window --n 200       # about 2 minutes, should end "verdict: TRUSTED"
```

(On Mac or Linux use `.venv/bin/` instead of `.venv\Scripts\`.)

**Check:** `canary status` answers, and http://127.0.0.1:8100 opens. The dashboard login is in `.env.local`:
read it **off camera**, log in, and close the file. Never show `.env.local`, `.env.stack` or any key on screen.

---

## Part 1: Screen recording

### Browser

Use a separate browser window with no other tabs, no bookmarks bar and no signed-in email. Zoom 80%. Turn on
Windows Focus assist (Do not disturb) so no notifications appear. Open these tabs:

1. **Experiments** in the Flagsmith dashboard (the fake-win experiment appears here once the script creates it).
2. **Features**, filtered to `canary_pipeline_trusted`. The toggle shows on/off; clicking the flag shows its
   value (the verdict JSON).
3. `site/index.html` from your clone (the results page; open the file in the browser).
4. The README on GitHub.

### OBS

**Canvas:** 1920x1080, 30 fps. Recording format MKV (Settings > Output), then File > Remux to MP4 afterwards; MKV
survives a crash. Two sources: *Window Capture* of the browser and *Window Capture* of Windows Terminal. **Mute the
mic and desktop audio** in OBS: the voice is recorded separately.

| OBS scene | Hotkey | Layout | Use for |
|---|---|---|---|
| **A: Dashboard** | F1 | Browser full screen | Scene 1 (the fake win), scene 7 (results page, README) |
| **B: Split** | F2 | Browser on the left, 768 px wide (40%); terminal on the right, 1152 px (60%) | Scenes 3, 4 and 5: the flag flips |
| **C: Terminal** | F3 | Terminal full screen | Scene 2 (`verify` lines are long), scene 6 |

Terminal: Windows Terminal, dark theme, font 18 to 20 pt. In scene B it's about 95 columns wide; long lines wrap,
which is fine.

**The dashboard doesn't refresh by itself.** Press **F5** in the browser right after the terminal prints
`trust flag updated`, then hold about 2 seconds on the result so there's a clean shot of the toggle.

### Record

1. Start recording in OBS on scene C (terminal).
2. Run **`.venv\Scripts\python scripts/demo_video.py`** (no `--experiment`). It first creates the Demo Shop
   experiment with 30% of control conversions lost (about 2 minutes), then runs every scene with a title
   before each one. The whole run takes about 10 minutes, mostly waiting; keep recording through it.
3. When the first scene finishes, the terminal prints `Flagsmith chance that treatment wins: 0.xxxx`.
   **Multiply by 100 and write it down: that's N1** (0.9931 means 99.3%) (it will be close to, but probably not exactly, the 99.3% in the README, because
   Flagsmith assigns users differently on each instance). Switch to scene A, open the experiment in the
   Experiments tab (refresh it), and hold 10 seconds on the chance to win.
4. Follow the shot list below, switching OBS scenes with F1 to F3.
5. In the last scene (*Rerun it on the fixed pipeline*), note the new chance to win: **N2**. It should be well
   below 0.95 (no winner); the script doesn't say it aloud, it's just on screen.
6. After the script ends: scene A, results page. Scroll slowly to **"Randomized blind holdout"** and hold 5
   seconds on "12/12" and "0/6". Then the README on GitHub: hold on the title and the figure.
7. Stop recording. The script saved the take to `results/video-take/<time>.txt`.

**Check before moving on:** in the *Every check...* scene, `verify` must say **"Winner rule ... met"** (Flagsmith
says treatment is winning, over 95%). If it doesn't, the fake win didn't come out on your instance: run
`demo_video.py` again from the start (it creates a fresh experiment, so the assignment changes). If the second
try also fails, message Aditya.

### Shot list (follows the titles `demo_video.py` prints)

| Title on screen | Voice-over scene | OBS scene | Do this | Keep in the cut |
|---|---|---|---|---|
| *Demo Shop tests a new checkout button* | 1 | C, then A | After the experiment is created, switch to A and show it in the dashboard | The chance to win (N1) and the split |
| *Every check on the experiment's own numbers passes* | 2 | C | Nothing; `verify` runs | The PASS lines and "Winner rule ... met". Caption: "Flagsmith's `srm_p_value` is null on rollout experiments (draft PR #8798), so aa-canary computes its own." |
| *aa-canary: an A/A test...* | 3 | B | Features tab; press **F5** when `trust flag updated` prints | Flag goes **off**, verdict UNTRUSTED (conversion_reconciliation), `canary status` RED |
| *Try to ship the winner* | 4 | B | Click the flag to show its value JSON | `ship` REFUSED next to the off toggle. **The key shot**; hold 3 s |
| *Fix the pipeline. The canary goes green.* | 5 | B | Press **F5** after `trust flag updated` | Flag back **on**, status GREEN |
| *The old experiment still can't ship* | 5 | B | Nothing | REFUSED with "was collecting data while the canary was red ... rerun it", next to the green flag |
| *Rerun it on the fixed pipeline* | 6 | C | Nothing | The new chance to win (N2): no winner |
| (after the script) | 7 | A | Results page, holdout section, then README | 12/12 and 0/6, then the README title and figure |

---

## Part 2: Voice-over

### Setup (5 minutes)

- **Room:** small and soft (curtains, bed, cupboard of clothes). Close windows, turn off fans and AC. No echoey
  bathroom or empty room.
- **Mic:** a headset or earphone mic is fine; a phone also works. Keep it **one hand-width (about 15 cm) from your
  mouth**, slightly to the side so "p" and "b" don't pop. Keep the same distance for every scene.
- **Software:** **Audacity** (free): Project Rate 48000 Hz, mono. Record, then File > Export > Export as WAV.
  A phone voice recorder at its highest quality also works; copy the files to the PC.
- **Level check:** say scene 1 once. The meter should peak around -12 dB to -6 dB, never touching 0 dB (red).
  Play it back with headphones: no hum, no fan, no echo. Fix the room before recording all seven.

### How to read

- One file per scene, named `scene1.wav` ... `scene7.wav`. Record each scene **2 or 3 times** in the same file,
  with a 2-second pause between takes; keep the best take in editing.
- Leave **1 second of silence** at the start and end of each file.
- **Pace:** calm and clear, about 130 words a minute: a little slower than normal conversation. Each scene has a
  target length; within 2 seconds either way is fine.
- **Tone:** a developer explaining a bug they found to a friend. Not a salesperson, not a news reader.
- **Bold** words get a little emphasis. A `/` is a short breath pause.
- Mistake mid-sentence? Pause, then restart the whole sentence. Cut the bad part in editing.

### Say these the same way every time

| Written | Say |
|---|---|
| aa-canary | "A-A canary" (the letters A, A, then "canary") |
| A/A test | "A-A test" |
| Flagsmith | "flag-smith" |
| N1, for example 99.3% | "ninety-nine point three percent" |
| SDK | "S-D-K" |

### Script (270 words, about 2:05 when read)

Put **your** numbers in: N1 from step 3 of the recording, rounded to one decimal, and in scene 6 the same number
rounded to a whole percent. Don't change any other number.

| # | Target length | Say |
|---|---|---|
| 1 | 22 s | "This checkout button does **nothing**. / Flagsmith says it has a **[N1] percent** chance to win. / Both versions convert at the same true rate, the split is healthy, and there's plenty of data. / So where did the winner come from? / This is self-hosted Flagsmith, and all traffic here is synthetic and labelled." |
| 2 | 16 s | "Every check that reads the experiment's **own** numbers passes. / The traffic split is fine, and even Flagsmith's own rule for calling a winner is met. / A gate that only looks at these numbers would **ship it**." |
| 3 | 24 s | "A-A canary is a permanent A-A test that runs through the same pipeline as your real experiments. / It sends known users through the Flagsmith S-D-K, keeps a **ledger** of what it sent, and checks what Flagsmith counted. / Conversions are going missing on one side: the app sent more than Flagsmith counted. / Verdict: **untrusted**." |
| 4 | 13 s | "The verdict lives in a Flagsmith flag, so any deploy script or our GitHub Action can read it. / We try to ship the winner, / and the gate **refuses**." |
| 5 | 16 s | "Fix the pipeline and the canary turns **green**. / But the old experiment **still** can't ship: it was collecting data while the pipeline was broken. / That data is damaged, so the experiment has to be rerun." |
| 6 | 10 s | "Rerun on the fixed pipeline, the same button shows **no winner**. / The [N1, whole percent] percent came from the pipeline, / not the button." |
| 7 | 23 s | "Then a **blind** test: we locked the code, and public randomness picked the faults afterwards. / Twelve faulty runs, **all twelve caught**, and no false alarms in six clean ones. / It's a small sample, and every number is in the repo. / A-A canary: / don't ship a winner your pipeline made up." |

Scene 7's numbers come from `results/holdout-random/analysis.json` (12 of 12 faulty flagged, 0 of 6 clean
flagged). If a line feels awkward to say, keep the meaning and the numbers.

**Check:** listen to all seven files once with headphones.

---

## Part 3: Edit

Any editor works: **Clipchamp** (built into Windows 11), **DaVinci Resolve** (free) or **Shotcut** (free).

1. Put the seven voice files on the audio track first, in order, with about 0.5 s between scenes. That sets the
   timing; the total should land around 2:05 to 2:20.
2. Cut the screen recording to fit each voice-over scene, using the "Keep in the cut" column.
   - **Cut all waiting** (sending identities, the 5-minute results refresh).
   - Speed the progress lines (`sent 100/400 ...`) up to 4x instead of cutting them, so it's clear real traffic
     was sent.
   - Keep every verdict line and every refusal on screen long enough to read (at least 2 s).
3. **The first 5 seconds decide whether people keep watching.** Open on the dashboard showing the chance to win
   (no title card or logo first), with the first sentence of the voice-over.
4. Add the PR #8798 caption in scene 2. Optional: subtitles (Clipchamp and Resolve can generate them; check every
   number against the script).
5. Audio: normalise the voice to about -16 LUFS (or peak -1 dB). No music, or very quiet music.
6. Export: **1080p, 30 fps, H.264 MP4, under 2:30.** Watch it once end to end before uploading.

---

## Part 4: Upload and hand over

1. YouTube, **Unlisted**. Title: *A button that does nothing won [N1]% in Flagsmith (aa-canary)*.
   Description: the repo link first, then "A/A canary for Flagsmith experiments. All traffic is synthetic and
   labelled." Thumbnail: a frame of the split view with the flag off and REFUSED.
2. Open the link in an incognito window and check it plays in 1080p.
3. Push the take file, so every number in the video is in `results/` (this adds a new file; nothing existing
   changes):
   ```bash
   git add results/video-take/
   git commit -m "Video take"
   git push
   ```
   Only add `results/video-take/`. Never `git add .` (it could pick up `.env` files; the hook blocks most, but
   don't rely on it).
4. Send Aditya the YouTube link, the take file name, and N1. He adds the link to the README and submits.
5. Optional, for the README: export the *Try to ship the winner* shot (about 6 s, split view, flag off plus
   REFUSED) as a GIF under 5 MB and send it to Aditya.

## Rules for the video

- Every number on screen or in the voice-over must exist in `results/` (your take file counts once it's pushed).
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves". Never "first"
  or "only".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Don't mention the teammate-written holdout (it never ran). The only holdout in the video is the randomized one.
