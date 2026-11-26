# aa-canary

**A permanent A/A experiment that tells you when your self-hosted Flagsmith
experiment data can't be trusted, and blocks shipping a winner until it can.**

aa-canary runs a permanent A/A experiment on self-hosted Flagsmith with known
identities. It recomputes the sample-ratio check against the experiment's own
declared split and reconciles what the app sent against what Flagsmith counted.
The verdict goes into a Flagsmith flag, and `canary ship` refuses to roll out
any experiment's winner while that flag is red, missing or stale.

> Status: built during Toggle Wars (Nov 26-29, 2026), Track 03.
> Results and the demo video are being added. Every number below comes from `results/`.

## Why

An experiment platform can only be as good as the data reaching it. Exposures
get lost to ad blockers, slow pages, SDK buffers and broken collectors.
Conversion events get renamed. When that loss is uneven between arms, the
dashboard shows a confident winner that does not exist. Nothing on the page
looks wrong.

The standard defence is an A/A test (two identical arms, so any "winner" is a
pipeline problem) plus a sample-ratio mismatch (SRM) check. aa-canary runs that
defence continuously next to your real experiments and adds one check a ratio
test cannot do. **It counts what was actually sent.** If 25% of exposures vanish
from *both* arms, the ratio stays 50/50 and SRM passes, but sent-versus-counted
reconciliation catches it.

On Flagsmith 2.294.0 we observed `srm_p_value: null` on rollout-based
experiments, including our clean A/A windows. Flagsmith's draft PR
[#8798](https://github.com/Flagsmith/flagsmith/pull/8798) works on that
upstream. aa-canary computes its own SRM against the split each experiment
declares, so it does not depend on that fix.

## How it works

```text
   canary window (every N minutes)                         your deploy / rollout
 ┌───────────────────────────────────┐                   ┌──────────────────────┐
 │ 1. fresh A/A flag + experiment     │                   │ canary ship          │
 │ 2. 400 known identities via SDK ───┼──► Flagsmith ◄────┼─ 1. read trust flag  │
 │    (ledger: what was sent)         │    experiment     │ 2. verify experiment │
 │ 3. read results back               │    results        │ 3. Pause → 100% →    │
 │ 4. verify: SRM, reconciliation,    │                   │    check → End       │
 │    A/A "no winner", data present   │                   │  or REFUSE (exit 2)  │
 │ 5. write verdict to trust flag ────┼──► canary_pipeline_trusted ──────────────┘
 └───────────────────────────────────┘
```

| Check | Catches | Blind to |
|---|---|---|
| `results_available` | collector down, results job failing | — |
| `sample_ratio` (our own chi-square vs declared split) | one-sided loss, broken assignment | symmetric loss |
| `exposure_reconciliation` (sent vs counted per arm) | any exposure loss, including symmetric | loss before the app's own ledger |
| `conversion_reconciliation` | dropped or renamed conversion events | — |
| `aa_no_winner` | bias that makes identical arms "win" | small biases inside the noise |

## What happened

**A fake win, blocked.** Demo Shop tested a checkout button that does nothing
(both arms convert at 10%). With a pipeline that loses 30% of treatment
exposures from people who don't convert, Flagsmith reported a **97.0% chance
that treatment wins**, with `srm_p_value: null`. `canary ship` refused it.
Through a clean pipeline, the same button scored 36.2%: no winner
(`results/demo/`, `results/gate-demo/transcript.txt`).

**Dev fault sweep** (400 identities per window, thresholds untouched, `results/dev-sweep-1/`):

| Fault | Sent → counted (control / treatment) | Verdict | Caught by |
|---|---|---|---|
| none | 203/197 → 203/197 | TRUSTED | — |
| skewed_loss | 200/200 → 200/157 | UNTRUSTED | exposure + conversion reconciliation |
| nonconverter_loss | 190/210 → 190/152 | UNTRUSTED | exposure reconciliation |
| symmetric_loss | 205/195 → 163/149 | UNTRUSTED | exposure + conversion reconciliation |
| conversion_loss | 208/192 → 208/192 | UNTRUSTED | conversion reconciliation |
| event_rename | 205/195 → 205/195 | UNTRUSTED | conversion reconciliation |
| tiny_buffer (real SDK, `max_buffer_items=1`) | 192/208 → 147/147, 0 of 74 conversions | UNTRUSTED | exposure + conversion reconciliation |
| stop_reporting | 194/206 → 100/100 | UNTRUSTED | exposure + conversion reconciliation |
| none | 206/194 → 206/194 | TRUSTED | — |

7 of 7 faulty windows flagged, 0 of 2 clean windows flagged. These are **dev**
faults that the thresholds could be tuned on (they weren't). The sealed holdout
result is reported separately below once it runs.

**False alarms** (20 more clean windows, `results/dev-clean-20/`): **2 of 20**
clean windows were flagged. One failed the sample-ratio check (Flagsmith served
235/165 against 50/50, p = 0.00047). The other failed the A/A check (chance to
win 0.0028). Pooled over all 24 clean windows, assignment was balanced
(4,709 vs 4,691, p = 0.85), so we treat these as chance, not a Flagsmith bug.
Reconciliation never fired on a clean window. Because a ship gate that cries
wolf gets switched off, `confirm_statistical_failures` can require one
confirmation window before a statistics-only failure turns the canary red.
Whether the holdout uses it is fixed in the pre-registration.

What this shows, and what it doesn't: at 400 identities, **reconciliation did
all of the catching**. The sample-ratio check never fired on its own, even for
a 21% one-sided loss (p ≈ 0.02). A ratio test needs much more traffic to see
moderate loss, while counting what was sent sees it immediately. More findings
about Flagsmith itself are in [`docs/FLAGSMITH_NOTES.md`](docs/FLAGSMITH_NOTES.md).

## Where Flagsmith does the work

- **Assignment and exposure:** every canary identity is assigned and exposed by
  Flagsmith's own experiment, through the official Python SDK (`get_experiment_flag`).
- **Analysis:** counts, conversions and chance-to-win come from Flagsmith's
  results API. The canary recomputes only what it needs for an independent check.
- **Distribution of the verdict:** the trust verdict is a Flagsmith flag, so any
  service reads it with a normal SDK call. With Flagsmith removed, the canary
  has nothing to measure and the gate stays shut.
- **Rollout:** `canary ship` uses Flagsmith's Pause, rollout and End endpoints.

## Quickstart (about 5 minutes, needs Docker and Python 3.10+)

```bash
git clone https://github.com/inslot2525-ctrl/aa-canary && cd aa-canary
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # Windows: .venv\Scripts\pip
python scripts/make_env.py                                          # random local secrets
docker compose --env-file .env.stack up -d --wait                   # Flagsmith 2.294.0 on :8100
.venv/bin/python scripts/bootstrap.py                               # admin, project, trust flag
.venv/bin/python -m canary window                                   # one A/A window, about 2 min
.venv/bin/python -m canary status                                   # GREEN / RED
.venv/bin/python -m canary window --fault symmetric_loss            # break it on purpose
.venv/bin/python -m canary faults                                   # all injectable faults
```

On Windows, use `.venv\Scripts\python` wherever this says `.venv/bin/python`.
Offline tests: `python -m unittest discover -s tests`.

### Run the canary permanently (Docker)

```bash
docker compose --env-file .env.stack --profile canary up -d   # one A/A window every 15 minutes
docker compose --env-file .env.stack --profile canary run --rm canary status
```

### Use it on your own Flagsmith

Set `CANARY_FLAGSMITH_URL`, `CANARY_ADMIN_KEY` (organisation API key),
`CANARY_PROJECT_ID` and `CANARY_ENVIRONMENT_KEY`. Create a boolean flag named
`canary_pipeline_trusted`, then run `python -m canary watch --every 15`. Gate
your rollouts with `python -m canary ship --experiment <id> --winner <variant>`,
or read the flag yourself and treat off, missing or stale as "do not ship".

## How the evaluation was protected

Thresholds are tuned on the dev faults in `canary/faults.py` only. Om wrote a
holdout schedule of clean and faulty windows with parameters the builder never
saw, and committed only its hash before the lock. Verdicts stayed hidden until
the full run finished. See `experiment/PREREGISTRATION.md`.

## Limits

- The canary checks the pipeline its own traffic goes through. A fault that only
  affects other apps, SDKs or event names is invisible to it. `canary verify`
  covers part of this by checking any experiment's sample ratio directly.
- Loss that happens before the app writes its ledger cannot be reconciled.
- All traffic is synthetic and labelled (`aa-…` identities). Its job is to
  test the pipeline, not users.
- A passing canary means "no fault detected in the tested paths", not that
  results are correct.

## Built Nov 26-29, 2026

See `docs/BUILD_LEDGER.md` for what was learned before the event, what was
built during it, and how AI tools were used.

## License

MIT
