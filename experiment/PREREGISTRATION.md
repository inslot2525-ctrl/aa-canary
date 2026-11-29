# Pre-registration (DRAFT, owner: Om)

> **Status, Sat Nov 28 13:15 IST: not run.** The holdout schedule wasn't sealed and the `prereg-lock` tag
> wasn't pushed before our cutoff, so no holdout result exists. This file is kept as the protocol for anyone
> who wants to run a blind test. The README says the same.

Written and locked **before** the holdout windows run. After the lock tag
(`prereg-lock`) is pushed, nothing in this file, `thresholds.json` or the
verifier may change. If something must change, record it below as a deviation.

## Question

Does the canary mark clean pipelines TRUSTED and broken pipelines UNTRUSTED or
NO_DATA, on fault settings the builder never saw?

## Design

- **Dev faults:** the catalogue in `canary/faults.py`. Thresholds may be tuned on these only.
- **Holdout schedule:** written by Om alone, stored outside the repo until the
  run ends. Only its SHA-256 goes into `experiment/holdout.sha256` before the lock.
  It mixes clean windows and faults with parameters chosen by Om
  (custom specs are allowed, see `canary/faults.py:get_fault`).
- **Window:** fresh flag, metric, experiment and identities; 400 identities;
  A/A conversion rate 0.2; seeds from the schedule.
- **Run:** `python -m canary matrix experiment/holdout-schedule.json --name holdout`
  from a clean checkout of `prereg-lock`. Verdicts stay hidden until all windows finish.

## Outcomes, fixed now

| Name | Definition |
|---|---|
| Detection rate | faulty windows not marked TRUSTED / all faulty windows |
| False-alarm rate | clean windows not marked TRUSTED / all clean windows |
| Per-check attribution | which check fired, per fault family |

Expected false-alarm rate from statistics alone, before running: about 2-3%
(SRM alpha 0.001, plus the A/A chance-to-win band 0.01-0.99, plus
reconciliation, which should never fire on a clean pipeline).

## What we will report whatever happens

- Every window, including misses and false alarms.
- Faults the canary is not designed to see (drafted by the builder from the design; Om: edit or add):
  - loss below the tolerance (2% of exposures or conversions per arm), by design;
  - loss that happens before the app writes its ledger (the app never calls the SDK), because the ledger
    and Flagsmith then agree;
  - faults in parts of the pipeline the canary's traffic doesn't use: other SDKs, other apps, other event
    names, client-side code;
  - problems with real users' behaviour (bots, novelty effects), since the canary's traffic is synthetic.
- Flagsmith's own `srm_p_value` next to ours for every window.

## Decisions Om must make before the lock

1. **Statistics-only failures.** In the dev run of 20 clean windows (`results/dev-clean-20/`), 2 were
   flagged by statistical checks alone: one by the sample-ratio check (235/165 against 50/50, p = 0.00047)
   and one by the A/A check (chance to win 0.0028). Reconciliation never fired on a clean window. Options:
   (a) `"confirm_statistical_failures": false`: any failed check turns the canary red;
   (b) `"confirm_statistical_failures": true`: a window that fails only `sample_ratio` and/or
   `aa_no_winner` is confirmed with one more window, and the canary turns red only if that one fails too.
   Both are implemented. Set the value in `thresholds.json` and write the reason here, **before** the holdout.
2. Holdout size and the mix of clean and faulty windows (suggested: 12-16 windows, about a third clean).
3. What counts as a detection: any verdict other than TRUSTED (UNTRUSTED or NO_DATA). Suggested as written.

## Randomized holdout (replaces the teammate-written holdout)

Written Sat Nov 28, 2026, before the `holdout-lock` tag. The teammate-written holdout above did not run.
This one needs no person to choose faults: the schedule is drawn from public randomness that does not
exist until after the lock, so nobody can tune the checks or thresholds to it.

**Locked at the `holdout-lock` tag:** `canary/` (including `verify.py`, `stats.py`, `window.py`),
`experiment/thresholds.json` as it stands (`confirm_statistical_failures: false`, the setting every other
result was measured with), and `scripts/draw_holdout.py` with its fault families, weights and ranges.

**Randomness:** drand's default chain (api.drand.sh). The round used is the first one whose time is at least
600 seconds after the tagged commit's time. `scripts/draw_holdout.py fetch` saves it to
`experiment/holdout-random/beacon.json`; `draw` turns it into `schedule.json`; `check` lets anyone recompute
both from drand.

**Schedule:** 18 windows of 400 identities, 5 to 8 of them clean, the rest drawn from nine fault families
(one-arm and two-arm exposure loss, non-converter exposure loss, one-arm and two-arm conversion loss, mixed
exposure and conversion loss, collector down, renamed event, small SDK buffer) with loss rates as low as 3%.

**What this does and doesn't test:** the fault *families* come from the same catalogue the dev faults use,
written by the verifier's author. The *parameters* (rates, arms, combinations), the seeds and the clean/faulty
mix are unknown to anyone until the beacon round is published. This is weaker than faults invented by someone
else, and much stronger than the dev results.

**Run:** `python -m canary matrix experiment/holdout-random/schedule.json --name holdout-random` from the
tagged code. Verdicts stay hidden until every window has run.

**Outcomes, fixed now:**
- Primary: detection rate (faulty windows not TRUSTED / faulty windows) and false-alarm rate (clean windows
  not TRUSTED / clean windows), each with a 95% Clopper-Pearson interval.
- Secondary: results by family and by how many events the fault actually removed (`sent.fault_dropped`,
  recorded by the traffic code). A loss-type window where the fault removed no events is reported as
  "nothing was removed" next to its verdict, not dropped from the table.
- Every window is reported, with which check fired.

## Deviations

- **Interrupted run, resumed with the same schedule.** On Nov 28 the host ran low on memory and the matrix
  process was killed during slot 3 (window `w20261128134352`), after its traffic was sent and before any
  results were read or any verdict was computed. Its ledger is kept in `results/holdout-random/` and it has
  no verdict file. On Nov 29 at 10:21 IST the run was resumed from slot 3 with the same schedule and seeds,
  on unchanged code (`git diff holdout-lock` shows no change under `canary/` or to
  `experiment/thresholds.json`). Slots 0 to 2 were not rerun. Verdicts stayed hidden until all 18 windows
  had run.
- After the run: the `canary init` help text was changed from "watch --every 15" to "--every 60" to match
  the hourly default. Text only; the verifier did not change.
