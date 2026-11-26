# Demo runbook (video, 2:30 max)

Before recording: the stack is up, `.env.local` exists, and the terminal font is large. Keep the Flagsmith
dashboard open at http://127.0.0.1:8100 in a second window.

| Time | Screen | Say (short) | Command |
|---|---|---|---|
| 0:00-0:15 | Flagsmith dashboard: "New checkout button", treatment ~97% to win | "Flagsmith says our new button wins. It doesn't. The button does nothing." | (prepared earlier with `python scripts/demo_shop.py --fault nonconverter_loss`) |
| 0:15-0:30 | Terminal | "We try to ship it." | `python -m canary ship --experiment <id> --winner treatment` → **REFUSED** |
| 0:30-1:00 | Diagram from README | "A permanent A/A test runs through the same pipeline. Known identities in, we count what comes out." | — |
| 1:00-1:25 | Terminal | "Here's the canary catching the broken pipeline." | `python -m canary window --fault nonconverter_loss` → UNTRUSTED (exposure_reconciliation, aa_no_winner) |
| 1:25-1:40 | Dashboard → flag `canary_pipeline_trusted` is OFF | "The verdict lives in a Flagsmith flag, so any deploy script can read it." | `python -m canary status` → RED |
| 1:40-2:00 | Terminal | "Fix the pipeline. The canary goes green. Rerun the experiment honestly." | `python -m canary window` → TRUSTED; `python scripts/demo_shop.py` (clean) → no winner |
| 2:00-2:20 | Results page | "Sealed holdout faults: what we caught, and what we missed." | open `site/index.html` |
| 2:20-2:30 | README top | "aa-canary: don't ship a winner your pipeline made up." | — |

Rules for the video
- Every number on screen must exist in `results/`.
- Say "synthetic, labelled traffic". Say "no fault detected in the tested paths", never "proves".
- Mention Flagsmith draft PR #8798 when showing `srm_p_value: null`.
- Upload as Unlisted, check playback while logged out, 1080p.
