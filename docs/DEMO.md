# Demo video (2:30 max)

## Record

1. Stack up, and run `python -m canary status` once so you know it answers. Terminal font at least 20 pt.
2. Open the Flagsmith dashboard (http://127.0.0.1:8100, login in `.env.local`) on **experiment 40, "New checkout
   button"**. It shows the 99.3% result that the README and `docs/fake-win.svg` use.
3. Start OBS, then run **`python scripts/demo_video.py --experiment 40`**. It prints a title before each scene and
   saves the take to `results/video-take/` for fact-checking. Cut the waiting in editing.
4. Record the voice-over separately, then lay it over the cut.

**First 5 seconds decide whether people keep watching.** Open on the 99.3% (scene A, no title card first) with
the first sentence of the voice-over. Put the `demo_video.py` title cards after it.

**YouTube upload:** title *A button that does nothing won 99.3% in Flagsmith (aa-canary)*. Thumbnail: a frame
of the split view with the flag off and REFUSED, or `docs/fake-win.svg`. Description: the repo link first.

## OBS layout: show the flag changing

The moment to capture is the Flagsmith flag `canary_pipeline_trusted` switching **off** while the terminal
says UNTRUSTED, then the deploy being refused. The dashboard is on screen for that, not just the terminal.

**Before you start (privacy):** don't open `.env.local` or any key on camera; log in to the dashboard before
recording. Use a browser window with no other tabs, no bookmarks bar and no signed-in email. Turn on Windows Focus
assist (Do not disturb) so no notifications appear.

**Canvas:** 1920x1080, 30 fps. Two sources: *Window Capture* of the browser and *Window Capture* of Windows Terminal.

| OBS scene | Hotkey | Layout | Use for |
|---|---|---|---|
| **A: Dashboard** | F1 | Browser full screen | Scene 1 (experiment 40 at 99.3%) |
| **B: Split** | F2 | Browser on the left, 768 px wide (40%); terminal on the right, 1152 px (60%) | Scenes 3, 4 and 5: the flag flips |
| **C: Terminal** | F3 | Terminal full screen | Scene 2 (`verify` lines are long), scene 6 |

- Terminal: Windows Terminal, dark theme, font 18 pt in scene C. In scene B it's 1152 px wide, which fits about
  95 columns; long lines wrap, which is fine.
- Browser zoom 80% so the Features list fits in 768 px. Open two tabs before recording:
  1. **Experiment 40** (Experiments, "New checkout button"), for scene 1.
  2. **Features**, filtered to `canary_pipeline_trusted`, for scenes 3-5. The toggle shows on/off; clicking the
     flag shows its value (the verdict JSON).
- **The dashboard doesn't refresh by itself.** Press **F5** in the browser right after the terminal prints
  `trust flag updated`. Pause about 2 seconds on the result so the editor has a clean shot of the toggle.

### Shot list (follows the titles `demo_video.py` prints)

| Title on screen | OBS scene | Do this | Keep in the cut |
|---|---|---|---|
| *Demo Shop tests a new checkout button* | A | Experiment 40 tab; hover over 99.3% | 99.3% and the 972/1028 split, about 8 s |
| *Every check on the experiment's own numbers passes* | C | Nothing; `verify` runs | The PASS lines and "Winner rule ... met". Add a caption: "Flagsmith's `srm_p_value` is null on rollout experiments (draft PR #8798), so aa-canary computes its own." |
| *aa-canary: an A/A test...* | B | Features tab; when `trust flag updated` prints, press **F5** | Flag goes **off**, the verdict UNTRUSTED (conversion_reconciliation), `canary status` RED |
| *Try to ship the winner* | B | Click the flag to show its value JSON | `ship` REFUSED next to the off toggle. This is the key shot; hold it 3 s |
| *Fix the pipeline. The canary goes green.* | B | Press **F5** after `trust flag updated` | Flag back **on**, status GREEN |
| *The old experiment still can't ship* | B | Nothing | REFUSED with "was collecting data while the canary was red ... rerun it", next to the green flag. Say why in the voice-over |
| *Rerun it on the fixed pipeline* | C | Nothing | "Flagsmith chance that treatment wins" near 0.07 (no winner; exact number varies by run) |
| (after the script) | A, then browser | Open `site/index.html`, then the README on GitHub | Results tables, then the README title and figure |

**Cut:** all waiting (sending identities, results refresh). Keep every verdict line and every refusal. Speed up
the progress lines (`sent 100/400 ...`) to 4x instead of cutting them, so it's clear real traffic was sent.

**For the README:** export the *Try to ship the winner* shot (about 6 s, split view, flag off plus REFUSED) as a GIF
under 5 MB, and add it under the README title.

## Voice-over (about 330 words, which fits 2:30)

| Scene (title on screen) | Show | Say |
|---|---|---|
| 1. *Demo Shop tests a new checkout button* (0:00-0:20) | Dashboard, experiment 40 | "This checkout button does nothing. Flagsmith says it has a 99.3% chance to win. Both versions convert at the same true rate, the split is healthy, and there's plenty of data. So where did the winner come from? This is self-hosted Flagsmith, and all traffic here is synthetic and labelled." |
| 2. *Every check on the experiment's own numbers passes* (0:20-0:40) | `canary verify` output | "Every check that reads the experiment's own numbers passes. The traffic split is fine, and even Flagsmith's own rule for calling a winner is met. A gate that only looks at these numbers would ship it." |
| 3. *aa-canary: an A/A test through the same pipeline* (0:40-1:05) | README diagram, then the window output | "aa-canary is a permanent A/A test that runs through the same pipeline as your real experiments. It sends known users through the Flagsmith SDK, keeps a ledger of what it sent, and checks what Flagsmith counted. Conversions are going missing on one side: the app sent more than Flagsmith counted. Verdict: untrusted." |
| 4. *Try to ship the winner* (1:05-1:25) | `canary status` RED, dashboard flag OFF, `ship` REFUSED | "The verdict lives in a Flagsmith flag, so any deploy script or our GitHub Action can read it. We try to ship the winner, and the gate refuses." |
| 5. *Fix the pipeline* and *The old experiment still can't ship* (1:25-1:50) | Window TRUSTED, status GREEN, `ship` REFUSED | "Fix the pipeline and the canary turns green. But the old experiment still can't ship: it was collecting data while the pipeline was broken. That data is damaged, so the experiment has to be rerun." |
| 6. *Rerun it on the fixed pipeline* (1:50-2:05) | demo_shop output | "Rerun on the fixed pipeline, the same button shows no winner. The 99% came from the pipeline, not the button." |
| 7. Results page, then README top (2:05-2:30) | `site/index.html`, README | "Then a blind test: we locked the code, and public randomness picked the faults afterwards. Twelve faulty runs, all twelve caught, and no false alarms in six clean ones. It's a small sample, and every number is in the repo. aa-canary: don't ship a winner your pipeline made up." |

Scene 7 numbers come from `results/holdout-random/analysis.json` (12 of 12 faulty flagged, 0 of 6 clean flagged).
Show the holdout table on the results page. Don't call it "proof", and don't mention the teammate holdout (it never ran).

Rules for the video
- Every number on screen must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Upload as Unlisted, check playback while logged out, 1080p.
