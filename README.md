# aa-canary

**Experiment gates check the numbers Flagsmith shows you. aa-canary checks
whether those numbers are complete.**

![Flagsmith reports a 99.3% chance the new button wins; 23 of 94 control conversion events never reached it](docs/fake-win.svg)

A Demo Shop experiment tested a checkout button with **no effect**: both arms
convert at the same true rate. The pipeline lost 30% of the control arm's
conversion events on the way to Flagsmith. Flagsmith reported:

| | |
|---|---|
| Chance that treatment wins | **99.3%** |
| Traffic split (sample-ratio check) | 972 / 1028, p = 0.21: **looks healthy** |
| Conversions per arm | 71 / 116: **well above the minimums** |

Every check that only reads the experiment's own results passes this one.
aa-canary doesn't, because it **counts what was sent**: 94 control conversions
left the app, and Flagsmith counted 71. Its verdict is red, and `canary ship`
refuses the rollout (`results/demo/`, `results/dev-sweep-1/`).

## What it is

A permanent A/A experiment on self-hosted Flagsmith. On a schedule (hourly by
default) it sends known identities through the same SDK and pipeline as your real experiments,
keeps a ledger of what it sent, and checks what Flagsmith counted:

- **sent vs counted, per arm:** exposures and conversions (catches loss that
  ratio tests can't see, including loss in both arms at once)
- **sample ratio against the declared split**, computed independently
- **A/A sanity:** two identical arms shouldn't produce a confident winner
- **data present:** results computed and fresh

The verdict is written to a Flagsmith flag, `canary_pipeline_trusted`. Any deploy
script reads it with a normal SDK call. `canary ship` refuses to roll out a
winner while the flag is red, missing or stale, and it keeps refusing an
experiment that was collecting data while the canary was red, even after the
pipeline is fixed: that data is already damaged, so the experiment must be rerun.
It also won't ship on noise: the winner needs Flagsmith's "winning" verdict
(over 95% chance to win) with every arm past Flagsmith's data floor (50
identities and 5 conversions), and, as our own stricter addition, a 95%
credible interval that clears zero.

> Built during Toggle Wars (Nov 26-29, 2026), Track 03. All traffic is synthetic
> and labelled. Every number in this README comes from a file in `results/`.

## Why a canary, not just a better gate

Exposures get lost to ad blockers, slow pages, SDK buffers and broken
collectors, and conversion events get renamed or dropped. When that loss is
uneven between arms, the dashboard shows a winner that doesn't exist. A gate
that reads only Flagsmith's own numbers can catch a skewed split or an arm with
zero conversions. It can't see **partial** loss that keeps the split balanced:
for that you need to know what was sent. An A/A test with a ledger is the
cheapest way to know.

Flagsmith's own guide to [A/A testing](https://www.flagsmith.com/blog/aa-testing)
describes an A/A test as calibration, suggests cross-checking the experiment
tool's basic numbers against an independent source, and warns that one clean
run is only a checkpoint: "A clean result does not buy you permanent trust."
aa-canary does both continuously. The ledger is the independent source, and a
fresh A/A window runs on a schedule (hourly by default).

Flagsmith's [statistics docs](https://docs.flagsmith.com/experimentation/statistics)
describe a sample-ratio warning (one-in-a-thousand imbalance, from 100
identities) and say that when it fires, don't act on the results, listing
dropped events among the causes. On 2.294.0 the results API returned
`srm_p_value: null` for every experiment we ran (see Flagsmith draft PR
[#8798](https://github.com/Flagsmith/flagsmith/pull/8798)), so aa-canary
computes the same check itself, with the same threshold and minimum, from each
experiment's declared split. A ratio check still can't see loss that keeps the
split balanced, which is the case reconciliation covers.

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

**Fake wins, blocked.** Demo Shop tested a checkout button that does nothing
(both arms convert at 10%), through three pipelines (`results/demo/`):

| Pipeline | Flagsmith: chance treatment wins | Split check | What catches it |
|---|---|---|---|
| 30% of control conversions lost | **99.3%** | passes (p = 0.21) | only conversion reconciliation |
| 30% of treatment non-converter exposures lost | **97.0%** | fails (p = 0.00047) | reconciliation and our SRM check |
| clean | 36.2% | passes | nothing to catch: no winner |

After the pipeline was fixed and the canary turned green, `canary ship` still
refused the 99.3% experiment, because it had been collecting data while the
canary was red. Rerun on the fixed pipeline, the same button showed no winner
(6.6% chance), so nothing shipped (`results/video-take/`). The red/green gate
behaviour, including a real rollout through the gate, is in
`results/gate-demo/transcript.txt`.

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
faults that the thresholds could be tuned on (they weren't). They were written
by the same person who wrote the verifier, so read 7 of 7 as a dev result. The
measured detection rate comes from the randomized blind holdout below: **12 of
12** faulty windows flagged, 0 of 6 clean.

**False alarms** (20 more clean windows, `results/dev-clean-20/`): **2 of 20**
clean windows were flagged. One failed the sample-ratio check (Flagsmith served
235/165 against 50/50, p = 0.00047). The other failed the A/A check (chance to
win 0.0028). Pooled over all 24 clean windows, assignment was balanced
(4,709 vs 4,691, p = 0.85), so we treat these as chance, not a Flagsmith bug.
Reconciliation never fired on a clean window. Because a ship gate that cries
wolf gets switched off, `confirm_statistical_failures` can require one
confirmation window before a statistics-only failure turns the canary red.
It is off by default, and every number on this page was measured with it off.

**What running it costs.** Each window sends 400 identities, and each one is a
single Flagsmith identity request; Flagsmith's usage data doesn't list the
conversion events (`results/flagsmith-checks/api-usage.json`). This instance's
subscription metadata reports an allowance of 50,000 API calls a month. In the
2.294.0 source, self-hosted Flagsmith only restricts an organisation over its
allowance when `ENABLE_API_USAGE_ALERTING` is on, which is off by default; we
haven't run past the limit to confirm. The false reds in the table use the
observed 2 of 20, a small sample (95% interval about 1% to 32%).

| Window every | Identity requests a day | A month | False reds a day at 2 in 20 |
|---|---:|---:|---:|
| 15 minutes | 38,400 | about 1.15 million | about 10 |
| 1 hour | 9,600 | about 288,000 | about 2.4 |
| 6 hours | 1,600 | about 48,000 | about 0.4 |

So the cadence is a trade-off: frequent windows catch a broken pipeline sooner
but cost more and raise more false alarms. The default is hourly, which fits
the 90-minute limit on a verdict's age. Every 6 hours fits a 50,000-call
allowance: run `canary watch --every 360` and set `CANARY_MAX_AGE_MINUTES=420`,
or the verdict goes stale between windows and the gate closes.
`confirm_statistical_failures` should cut false reds further, since both false
alarms were statistical, but we haven't measured by how much.

What this shows, and what it doesn't: at 400 identities, **reconciliation did
all of the catching**. The sample-ratio check never fired on its own, even for
a 21% one-sided loss (p ≈ 0.02). A ratio test needs much more traffic to see
moderate loss, while counting what was sent sees it immediately. More findings
about Flagsmith itself are in [`docs/FLAGSMITH_NOTES.md`](docs/FLAGSMITH_NOTES.md).

**How much loss each check can see.** A simulation with the same check
functions and thresholds (`scripts/sensitivity.py`, 2,000 windows per point;
synthetic, no Flagsmith involved) gives the curve behind that observation:

![Share of simulated 400-identity windows flagged by loss rate: counting what was sent catches 5% loss almost always; the sample-ratio test catches 20% one-sided loss in about 12% of windows and never sees loss in both arms or lost conversions](docs/sensitivity.svg)

| 400 identities per window | Sample-ratio test fires | Counting what was sent fires |
|---|---:|---|
| 5% of one arm's exposures lost | 0.35% | 98.2% |
| 20% of one arm's exposures lost | 11.8% | 100% |
| 20% of both arms' exposures lost | 0.15% | 100% |
| 10% of one arm's conversions lost | 0.15% | 98.2% |

With 10,000 identities the ratio test catches 10% one-sided loss 97% of the
time, but loss in both arms and lost conversions stay invisible to it at any
size (`results/sensitivity/sensitivity.json`). The flip side: at 400
identities a single lost conversion already exceeds the 2% tolerance, so
reconciliation flags 1% conversion loss in 30.5% of windows. That's by design
for a synthetic canary, whose pipeline should lose nothing, but a pipeline with
small, accepted loss needs a larger tolerance.

## Where Flagsmith does the work

- **Assignment and exposure:** every canary identity is assigned and exposed by
  Flagsmith's own experiment, through the official Python SDK (`get_experiment_flag`).
- **Analysis:** counts, conversions and chance-to-win come from Flagsmith's
  results API. The canary recomputes only what it needs for an independent check.
- **Distribution of the verdict:** the trust verdict is a Flagsmith flag, so any
  service reads it with a normal SDK call. Its value carries a plain-English
  reason that shows in the dashboard and in `canary status`, for example
  `UNTRUSTED: treatment exposures: 203 sent, 156 counted (-23%) ...`. With Flagsmith removed, the canary
  has nothing to measure and the gate stays shut.
- **Rollout:** `canary ship` uses Flagsmith's Pause, rollout and End endpoints.
- **Alerts:** Flagsmith's environment webhooks announce every verdict change.

## See the results without installing anything

Every window, ledger and verdict is in `results/` as JSON. With Python only (no
Docker, no Flagsmith server, no keys):

```bash
pip install -r requirements.txt
python -m canary replay                          # the 99.3% fake win, run through the real checks
python scripts/report.py results/dev-sweep-1     # fault sweep table
python scripts/report.py results/dev-clean-20    # false-alarm run
python scripts/build_site.py                     # rebuild site/index.html from results/
```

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
docker compose --env-file .env.stack --profile canary up -d   # one A/A window every hour
docker compose --env-file .env.stack --profile canary run --rm canary status
```

### Gate a deploy in GitHub Actions

The job fails when the trust flag is red, missing or stale. It needs only your
environment's client-side key, never an admin key.

```yaml
- uses: inslot2525-ctrl/aa-canary@main
  with:
    flagsmith-url: https://flagsmith.example.com
    environment-key: ${{ secrets.FLAGSMITH_ENVIRONMENT_KEY }}
```

### Gate a deploy with the Flagsmith CLI

Because the verdict is a normal flag, Flagsmith's own
[CLI](https://docs.flagsmith.com/integrating-with-flagsmith/CLI) can gate a
deploy with no aa-canary code installed:

```bash
export FLAGSMITH_API_URL=https://flagsmith.example.com     # bare host, no /api/v1/
export FLAGSMITH_ENVIRONMENT_KEY_flagsmith_example_com=... # per-host key name, see the CLI docs
flagsmith eval canary_pipeline_trusted --test && ./deploy.sh
```

Tested with CLI v2.0.0 (`results/flagsmith-checks/cli-gate.txt`): it exits 1
when the canary is red and when no key is set. It does **not** check the
verdict's age: a 36-hour-old green verdict passed while `canary status` said
stale. If the canary can stop running unnoticed, use `canary status` or the
Action above, which also fail on a stale verdict.

### Get alerted when it turns red

The verdict is a flag, so Flagsmith's own environment webhooks (Environment
settings, Webhooks) send a `FLAG_UPDATED` event whenever it flips, with no
alerting code in aa-canary. The payload includes the flag's on/off state and
its value, so the plain-English reason arrives with the alert
(`results/flagsmith-checks/webhook-alert.json`):

```text
canary_pipeline_trusted  enabled: true -> false
UNTRUSTED: control conversions: 44 sent, 27 counted (-39%). Don't ship experiment winners until it is green.
```

Filter on `data.new_state.feature.name == "canary_pipeline_trusted"`: each
canary window creates its own A/A flag, which sends webhooks too. In our test
each change was delivered twice, so make the receiver tolerate duplicates.
Flagsmith rejects webhook URLs on private networks unless the host is listed in
its `SSRF_ALLOWED_HOSTS` setting; a public HTTPS endpoint needs no change.

### Use it on your own Flagsmith

```bash
pip install git+https://github.com/inslot2525-ctrl/aa-canary
export CANARY_FLAGSMITH_URL=https://flagsmith.example.com
export CANARY_ADMIN_KEY=...            # organisation API key (keep it in a secret store)
export CANARY_PROJECT_ID=12
export CANARY_ENVIRONMENT_KEY=...      # the environment your experiments run in
canary init                            # creates the trust flag, checks the warehouse connection
canary window                          # one A/A window
canary watch --every 60                # the permanent canary (cost: see above)
```

Gate rollouts with `canary ship --experiment <id> --winner <variant>`, the
GitHub Action or Flagsmith CLI above, or by reading the `canary_pipeline_trusted` flag yourself:
treat off, missing or stale as "do not ship".

## Randomized blind holdout

The dev results above use faults written by the verifier's author. To measure
detection on faults nobody picked, the code, thresholds and a schedule
generator were frozen at the git tag `holdout-lock` (Nov 28, 18:51 IST). The
schedule was then drawn from public randomness published after that tag:
[drand](https://drand.love) round 6681390 (19:02 IST), the first round at
least 10 minutes after the lock. The randomness picked how many windows were
clean, which fault family each faulty window got, and every loss rate (as low
as 4%). Verdicts stayed hidden until all 18 windows had run
(`results/holdout-random/`, analysis in `analysis.json`, protocol in
`experiment/PREREGISTRATION.md`).

| | Flagged | 95% interval (Clopper-Pearson) |
|---|---|---|
| Faulty windows (detection) | **12 of 12** | 73.5% to 100% |
| Clean windows (false alarms) | **0 of 6** | 0% to 45.9% |

| Slot | Fault drawn | Events the fault removed | Verdict | Checks that fired |
|---|---|---|---|---|
| 0, 2, 4, 5, 15, 16 | none | 0 | TRUSTED (all 6) | — |
| 1 | 5.4% control exposures + 20% treatment conversions | 15 | UNTRUSTED | exposure + conversion reconciliation, A/A |
| 3 | 27% treatment exposures | 56 | UNTRUSTED | exposure + conversion reconciliation |
| 6 | collector stops after 48.7% of traffic | 240 | UNTRUSTED | exposure + conversion reconciliation |
| 7 | 30.3% / 46% conversions, both arms | 38 | UNTRUSTED | conversion reconciliation |
| 8 | 7.1% treatment non-converter exposures | 14 | UNTRUSTED | exposure reconciliation |
| 9 | 21.4% / 17.8% exposures, both arms | 79 | UNTRUSTED | exposure + conversion reconciliation |
| 10 | 10.2% treatment conversions | 5 | UNTRUSTED | conversion reconciliation |
| 11 | 4% control exposures + 19.8% treatment conversions | 18 | UNTRUSTED | exposure + conversion reconciliation, A/A |
| 12 | 19.1% control exposures + 8.7% treatment conversions | 36 | UNTRUSTED | sample ratio, exposure + conversion reconciliation |
| 13 | conversion event renamed (`_v2`) | 0 dropped, all renamed | UNTRUSTED | conversion reconciliation |
| 14 | 10.7% control conversions | 3 | UNTRUSTED | conversion reconciliation |
| 17 | 10.6% / 6.8% exposures, both arms | 32 | UNTRUSTED | exposure + conversion reconciliation |

The sample-ratio check fired in 1 of the 12 faulty windows; reconciliation
fired in all 12. The smallest fault caught removed 3 conversion events.

What this does and doesn't show:

- The fault **families** come from our own catalogue (8 of its 9 were drawn;
  the small-SDK-buffer family wasn't). Randomness chose the parameters, not
  the kinds of fault. A fault type we never thought of is not covered.
- 18 windows is a small sample: the intervals above are wide, and a 0 of 6
  false-alarm count is consistent with the 2 of 20 rate seen in dev.
- The run was interrupted once by low memory on the host (slot 3, before any
  verdict) and resumed from that slot with the same seeds; see Deviations in
  the pre-registration.

Check it yourself: `python scripts/draw_holdout.py check` confirms the saved
round is the one the lock-time rule picks, re-fetches it from drand and
compares its randomness with the saved beacon, then redraws the schedule and
confirms it matches the one that ran.
`python scripts/analyze_holdout.py results/holdout-random experiment/holdout-random/schedule.json`
recomputes the tables.

### Run a blind test with your own faults

Someone else writes a schedule (format:
`experiment/dev-schedule.json`, custom fault specs in `canary/faults.py`),
then `python scripts/seal.py seal <schedule>` and commits the hash.
`canary matrix <schedule> --sealed experiment/holdout.sha256` refuses a
schedule that doesn't match it and records the schedule hash, code commit and
thresholds with the results. The protocol is in `experiment/PREREGISTRATION.md`.

## Limits

- The canary checks the pipeline its own traffic goes through. A fault that only
  affects other apps, SDKs or event names is invisible to it. `canary verify`
  covers part of this by checking any experiment's sample ratio directly.
- Loss that happens before the app writes its ledger cannot be reconciled.
- All traffic is synthetic and labelled (`aa-…` identities). Its job is to
  test the pipeline, not users.
- A passing canary means "no fault detected in the tested paths", not that
  results are correct.
- Tested only with the Flagsmith-database warehouse on self-hosted 2.294.0,
  which Flagsmith's docs describe as meant for trying out experimentation.
  ClickHouse and Databricks warehouses are untested.
- At 400 identities per window, the sample-ratio check fired in 1 of 12
  faulty holdout windows; it needs much more traffic to see moderate loss.
- The randomized holdout drew parameters at random but fault families from our
  own catalogue, and ran 18 windows. A teammate-written blind holdout was
  planned but never ran.

## Built Nov 26-29, 2026

See `docs/BUILD_LEDGER.md` for what was learned before the event, what was
built during it, and how AI tools were used.

## License

MIT
