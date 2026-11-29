# Runbook

Everything needed to run, evaluate, record and submit aa-canary, in order.
Commands assume the repo root and a virtualenv at `.venv` (on Windows, use
`.venv\Scripts\python` for `python`).

## 0. Set up a machine (about 10 minutes)

```bash
git clone https://github.com/inslot2525-ctrl/aa-canary && cd aa-canary
python -m venv .venv && .venv/bin/pip install -r requirements.txt
git config core.hooksPath .githooks        # secret scan before every commit
python -m unittest discover -s tests       # all should pass
python scripts/make_env.py                 # .env.stack (random secrets, never commit)
docker compose --env-file .env.stack up -d --wait
python scripts/bootstrap.py                # .env.local (admin key + dashboard login, never commit)
python -m canary window --n 200            # about 2 minutes, should end "verdict: TRUSTED"
```

Dashboard: http://127.0.0.1:8100. The login is in `.env.local`.

**API call budget.** The free self-hosted plan reports a limit of 50,000 API calls. Check the count with:

```bash
python -c "import sys;sys.path.insert(0,'.');from canary.config import load_settings;from canary.flagsmith_api import Admin;s=load_settings();print(Admin(s.api,api_key=s.admin_key).get('/organisations/1/usage-data/total-count/'))"
```

A window uses about 450 calls. If the limit is ever enforced and the stack stops answering, start fresh with
`docker compose --env-file .env.stack down -v`, delete `.env.local`, then `up` and `bootstrap.py` again.

## 1. Holdout (the main result)

> **Replaced.** This teammate-written holdout never ran. The holdout that did run is the randomized one in
> `experiment/PREREGISTRATION.md` ("Randomized holdout"): locked at tag `holdout-lock`, schedule drawn from
> drand round 6681390, verify with `python scripts/draw_holdout.py check`, analyse with
> `python scripts/analyze_holdout.py results/holdout-random experiment/holdout-random/schedule.json`.
> The steps below are kept for anyone who wants a teammate-written holdout of their own.

Only the holdout author sees the schedule before the run. The builder never sees it.

1. **Write** `holdout-schedule.json` **outside the repo folder**: 12-16 windows, about a third clean
   (`"fault": "none"`), the rest custom faults with parameters you choose. Include at least one fault you
   expect the canary to miss. Format and fields: see the docstring of `get_fault` in `canary/faults.py`. Example:
   ```json
   {"n": 400, "windows": [
     {"fault": "none", "seed": 501},
     {"fault": {"name": "h1", "exposure_loss": {"control": 0.08, "treatment": 0.08}}, "seed": 502},
     {"fault": {"name": "h2", "conversion_loss": {"treatment": 0.15}}, "seed": 503},
     {"fault": {"name": "h3", "stop_after": 0.9}, "seed": 504},
     {"fault": {"name": "h4", "exposure_loss": {"treatment": 0.01}}, "seed": 505}
   ]}
   ```
2. **Check and seal** (prints only counts, never the faults):
   ```bash
   python scripts/seal.py check ../holdout-schedule.json
   python scripts/seal.py seal  ../holdout-schedule.json
   git add experiment/holdout.sha256 && git commit -m "Seal holdout schedule" && git push
   ```
3. **Pre-register:** finish `experiment/PREREGISTRATION.md`, including the decisions section, and
   `experiment/thresholds.json` (remove `_status`). Commit, then lock:
   ```bash
   git tag prereg-lock && git push origin prereg-lock
   git ls-remote --tags origin                # confirm the tag is on GitHub
   ```
4. **Run** from the locked code (takes about 6 minutes per window; verdicts stay hidden):
   ```bash
   git checkout prereg-lock
   python -m canary matrix ../holdout-schedule.json --name holdout --sealed experiment/holdout.sha256
   git checkout main
   ```
   If it stops, run the same command again: finished windows are skipped.
5. **Publish** the schedule and results, then analyse once:
   ```bash
   cp ../holdout-schedule.json experiment/holdout-schedule.json
   python scripts/seal.py verify experiment/holdout-schedule.json
   python scripts/report.py results/holdout
   python scripts/build_site.py
   git add experiment/holdout-schedule.json results/holdout site && git commit -m "Holdout results" && git push
   ```
6. **Write the verdict** in the README "How the evaluation was protected" section, with every miss and false
   alarm and the numbers from `results/holdout/summary.json`. Don't change thresholds afterwards. If something
   must change, add it to "Deviations" in the pre-registration.

## 2. Record the video

Script: `docs/DEMO.md`. Prepare the scenes first:

```bash
python scripts/demo_shop.py --fault conversion_loss --n 2000 --seed 21   # the 99% fake win; note the experiment id
python -m canary window --fault conversion_loss                          # canary goes red
python -m canary status
python -m canary ship --experiment <id> --winner treatment --dry-run     # REFUSED
python -m canary window                                                   # canary goes green
python -m canary status
```

`python scripts/demo_video.py` runs the whole terminal part as one take, with titles and pauses.
Every number on screen must exist in `results/`. Upload as **Unlisted**, 1080p, and check it plays while logged out.

## 3. Before going public (Saturday night)

```bash
python scripts/secret_scan.py --history    # must print "clean"
git status                                  # no .env files listed
```

Then: GitHub → Settings → General → Change visibility → Public. Open the repo while logged out and check
that the README renders, the video link plays, and `site/index.html` exists. Optional: Settings → Pages → deploy
from `main` / `site` folder.

## 4. Submit (Sunday 13:30-14:30 IST, hard deadline 20:00)

- Repo URL, video URL, track **03 Build on Open Source Flagsmith**, both team members.
- Paste the form text from the README's first section.
- Screenshot the confirmation.
