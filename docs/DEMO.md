# Demo runbook (video, 2:30 max)

Before recording: the stack is up, `.env.local` exists, and the terminal font is large. Keep the Flagsmith
dashboard open at http://127.0.0.1:8100 in a second window.

| Time | Screen | Say (short) | Command |
|---|---|---|---|
| 0:00-0:15 | Flagsmith dashboard: "New checkout button", treatment **99.3%** to win, split 972/1028 | "Flagsmith says our new button wins, the split is healthy, there's plenty of data. The button does nothing." | (prepared with `python scripts/demo_shop.py --fault conversion_loss --n 2000 --seed 21`) |
| 0:15-0:30 | Terminal | "Every check on the experiment's own numbers passes. We try to ship it." | `python -m canary verify --experiment <id>` (SRM p=0.21 passes), then `python -m canary ship ...` → **REFUSED** by the red canary |
| 0:30-1:00 | Diagram from README | "A permanent A/A test runs through the same pipeline. Known identities in, we count what comes out." | — |
| 1:00-1:25 | Terminal | "In the experiment, 94 control conversions were sent and Flagsmith counted 71. The canary's own A/A window, through the same pipeline, shows the same gap." (read the window's numbers off the screen) | `python -m canary window --fault conversion_loss` → UNTRUSTED (conversion_reconciliation) |
| 1:25-1:40 | Dashboard → flag `canary_pipeline_trusted` is OFF | "The verdict lives in a Flagsmith flag, so any deploy script can read it." | `python -m canary status` → RED |
| 1:40-2:00 | Terminal | "Fix the pipeline. The canary goes green. Rerun the experiment honestly." | `python -m canary window` → TRUSTED; `python scripts/demo_shop.py` (clean) → no winner |
| 2:00-2:20 | Results page | "Sealed holdout faults: what we caught, and what we missed." | open `site/index.html` |
| 2:20-2:30 | README top | "aa-canary: don't ship a winner your pipeline made up." | — |

Rules for the video
- Every number on screen must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Upload as Unlisted, check playback while logged out, 1080p.
