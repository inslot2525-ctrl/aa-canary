# aa-canary: notes for AI coding assistants

Read this file, `README.md`, `docs/TEAM_STATUS.md` and `docs/RUNBOOK.md` before changing anything.

## What this is

A Toggle Wars (WeMakeDevs x Flagsmith) entry, **Track 03: Build on Open Source Flagsmith**. Submission
deadline: **Sun Nov 29, 2026, 20:00 IST**. Team of two. Hard rule from the organisers: every team member must
be able to explain all submitted code.

aa-canary runs a permanent A/A experiment on self-hosted Flagsmith 2.294.0. Each window sends known
identities through the official Python SDK, keeps a ledger of what was sent, reads Flagsmith's results back
and decides TRUSTED / UNTRUSTED / NO_DATA. The verdict is written to a Flagsmith flag
(`canary_pipeline_trusted`). `canary ship` refuses to roll out an experiment winner when that flag is red,
missing or stale, when the experiment fails its own sample-ratio check, when the experiment was
collecting data while the canary was red, or when the proposed winner fails the winner rule: Flagsmith's
documented "winning" verdict (>95% chance to win) and data floor (50 identities, 5 conversions per arm), plus
our own stricter requirement that the credible interval clears zero. Never call the interval part Flagsmith's.

The differentiator, verified against about 11 competing entries: **they only check the numbers Flagsmith
shows; we reconcile them against what was actually sent.** The hero result is a 99.3% fake win with a
healthy split (p = 0.21) that only reconciliation catches (`results/demo/`, `docs/fake-win.svg`).

## Map

| File | Role |
|---|---|
| `canary/config.py` | Settings from `.env.local` or `CANARY_*` env vars; thresholds from `experiment/thresholds.json` |
| `canary/flagsmith_api.py` | Admin API client (stdlib only), experiment create/read/refresh, declared split, feature states |
| `canary/faults.py` | Fault catalogue and custom fault specs (`get_fault`) |
| `canary/traffic.py` | Known-identity traffic through the real SDK. Faults filter events inside the SDK's event processor |
| `canary/verify.py` | The checks: results_available, sample_ratio, exposure/conversion reconciliation, aa_no_winner |
| `canary/stats.py` | Chi-square survival function, SRM p-value, reconciliation rows |
| `canary/window.py` | One window end to end, optional confirmation window, writes `results/<run>/w*.json` |
| `canary/trust.py` | Publish and read the trust flag (fail closed), `last_untrusted_at` taint rule |
| `canary/ship.py` | Gate and ship: Pause, set the winner to 100%, check 20 new identities, End |
| `canary/__main__.py` | CLI: init, window, watch, matrix (with `--sealed`), verify, status, ship, faults, replay |
| `canary/replay.py` | The 99.3% fake win from saved results, through the real checks, no Flagsmith needed |
| `scripts/` | bootstrap, make_env, demo_shop, demo_video, report, build_site, make_figures, seal, check_rollout_order, secret_scan, draw_holdout (randomized holdout from drand), analyze_holdout, sensitivity + make_sensitivity_figure |
| `experiment/` | Pre-registration, thresholds, dev schedules, `holdout-random/` (drand beacon + drawn schedule) |
| `results/` | Every number we cite. Never edit by hand |

## Commands

```bash
python -m unittest discover -s tests        # offline, about 10 s
docker compose --env-file .env.stack up -d --wait
python -m canary window --n 200             # live, about 2 min
python scripts/report.py results/dev-sweep-1
```

## Rules (don't break these)

1. **Secrets:** never print, commit or paste `.env.stack`, `.env.local` or any key. The pre-commit hook
   (`git config core.hooksPath .githooks`) blocks most mistakes. If a key leaks, rotate it; don't rewrite history.
2. **Numbers:** every number in the README, the results page or the video must come from a file in `results/`.
   Regenerate the page with `scripts/build_site.py` and figures with `scripts/make_figures.py`; never type numbers in.
3. **Holdout integrity:** the holdout that ran is the randomized one (tag `holdout-lock`, drand round
   6681390, `experiment/PREREGISTRATION.md`). Its results in `results/holdout-random/` are never edited or
   rerun selectively. The teammate-written holdout (`prereg-lock`) never ran; never claim a result for it.
   Any change to thresholds or the verifier after the lock goes under "Deviations" in the pre-registration.
4. **Claims:** say "no fault detected in the tested paths", never "proves the data is correct". Say "synthetic,
   labelled traffic". Never say "first" or "only". Credit Flagsmith draft PR #8798 for the SRM-on-rollout issue,
   and don't present `srm_p_value: null` as our discovery (other teams found it too).
5. **README tone:** write for developers. Never address judges in the README.
6. **Scope:** no pull requests or issues to the upstream Flagsmith repo. Pre-event spike code (anything outside
   this repo) is never copied in.
7. **Flagsmith 2.294.0 facts the code relies on** (verified in `results/flagsmith-checks/`): Pause does not stop
   serving; the rollout can't change after End; results refresh at most once per 5 minutes per experiment; the
   SDK needs a normal event buffer plus `flush_events()`.

## Current state

See `docs/TEAM_STATUS.md`. As of Sun Nov 29, 11:45 IST: the software is built and pushed, CI is green, a
fresh clone passes the offline checks, and the history secret scan is clean. The randomized holdout finished:
12 of 12 faulty windows flagged, 0 of 6 clean (`results/holdout-random/analysis.json`). Numbers are frozen. Still to do: the video, making the repo public, the submission.
