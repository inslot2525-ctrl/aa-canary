# Demo video (2:30 max)

## Record

1. Stack up, and run `python -m canary status` once so you know it answers. Terminal font at least 20 pt.
2. Open the Flagsmith dashboard (http://127.0.0.1:8100, login in `.env.local`) on **experiment 40, "New checkout
   button"**. It shows the 99.3% result that the README and `docs/fake-win.svg` use.
3. Start OBS, then run **`python scripts/demo_video.py --experiment 40`**. It prints a title before each scene and
   saves the take to `results/video-take/` for fact-checking. Cut the waiting in editing.
4. Record the voice-over separately, then lay it over the cut.

## Voice-over (about 330 words, which fits 2:30)

| Scene (title on screen) | Show | Say |
|---|---|---|
| 1. *Demo Shop tests a new checkout button* (0:00-0:20) | Dashboard, experiment 40 | "This is a real Flagsmith experiment on a self-hosted instance. A new checkout button: 99.3% chance to win. The split is healthy and there's plenty of data. The problem: this button does nothing. Both versions convert at the same rate. All traffic in this demo is synthetic and labelled." |
| 2. *Every check on the experiment's own numbers passes* (0:20-0:40) | `canary verify` output | "Every check that reads the experiment's own numbers passes. The traffic split is fine, and even Flagsmith's own rule for calling a winner is met. A gate that only looks at these numbers would ship it." |
| 3. *aa-canary: an A/A test through the same pipeline* (0:40-1:05) | README diagram, then the window output | "aa-canary is a permanent A/A test that runs through the same pipeline as your real experiments. It sends known users through the Flagsmith SDK, keeps a ledger of what it sent, and checks what Flagsmith counted. Conversions are going missing on one side: the app sent more than Flagsmith counted. Verdict: untrusted." |
| 4. *Try to ship the winner* (1:05-1:25) | `canary status` RED, dashboard flag OFF, `ship` REFUSED | "The verdict lives in a Flagsmith flag, so any deploy script or our GitHub Action can read it. We try to ship the winner, and the gate refuses." |
| 5. *Fix the pipeline* and *The old experiment still can't ship* (1:25-1:50) | Window TRUSTED, status GREEN, `ship` REFUSED | "Fix the pipeline and the canary turns green. But the old experiment still can't ship: it was collecting data while the pipeline was broken. That data is damaged, so the experiment has to be rerun." |
| 6. *Rerun it on the fixed pipeline* (1:50-2:05) | demo_shop output | "Rerun on the fixed pipeline, the same button shows no winner. The 99% came from the pipeline, not the button." |
| 7. Results page, then README top (2:05-2:30) | `site/index.html`, README | "We tested it on seven kinds of pipeline fault and twenty clean runs, then on a sealed holdout of faults chosen by a teammate: **[X of Y caught, Z false alarms; fill in from `results/holdout/summary.json`]**. Every number is in the repo. aa-canary: don't ship a winner your pipeline made up." |

If the holdout doesn't run, scene 7 says: "We tested it on seven kinds of pipeline fault and twenty clean runs:
every fault caught, two false alarms. Every number is in the repo. aa-canary: don't ship a winner your pipeline made up."

Rules for the video
- Every number on screen must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Upload as Unlisted, check playback while logged out, 1080p.
