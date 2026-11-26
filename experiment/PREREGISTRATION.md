# Pre-registration (DRAFT, owner: Om)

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

1. **SRM-only failures.** In the dev clean run, one clean window was flagged
   only by the sample-ratio check: Flagsmith served 235/165 against a declared
   50/50 (p = 0.00047), with every sent identity counted. Options:
   (a) keep as is: any failed check turns the canary red;
   (b) an SRM-only failure triggers one confirmation window, and the canary
   turns red only if that also fails.
   Pick one **before** the holdout and write it here. If (b), the code change
   lands before `prereg-lock`.
2. Holdout size and the mix of clean and faulty windows (suggested: 12-16 windows, about a third clean).
3. What counts as a detection: any verdict other than TRUSTED (UNTRUSTED or NO_DATA). Suggested as written.

## Deviations

None yet.
