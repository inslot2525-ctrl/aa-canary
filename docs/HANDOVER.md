# Handover to Om

**Om, if Aditya isn't reachable on Friday, you own the project from here.** Everything you need is in
this repo. Nothing depends on Aditya's machine, and his Claude access ends Fri 13:30 IST.

## Step 1: let your Claude study the project before you change anything (about 30 minutes)

Open the repo in Claude Code (or your assistant) and paste this prompt as your **first message**:

> You're taking over a hackathon project mid-flight. Before doing anything else, study it deeply, and
> don't edit any file in this step.
>
> 1. Read `CLAUDE.md`, `README.md`, `docs/TEAM_STATUS.md`, `docs/RUNBOOK.md`, `docs/FLAGSMITH_NOTES.md`,
>    `experiment/PREREGISTRATION.md` and every file in `canary/`, `scripts/` and `tests/`.
> 2. Run `python -m unittest discover -s tests` and report the result.
> 3. Explain back to me, in plain words: what one canary window does from start to finish; what each check
>    in `canary/verify.py` catches and misses; how `canary ship` decides; and how the holdout is protected
>    (`scripts/seal.py`, `canary matrix --sealed`, the `prereg-lock` tag).
> 4. Open `results/dev-sweep-1/summary.json`, `results/dev-clean-20/summary.json` and `results/demo/` and
>    check that every number in `README.md` matches a file. List any number that doesn't.
> 5. Review the code like a strict reviewer: list real bugs, risky assumptions and anything a judge could
>    attack, ranked by severity. Don't fix anything yet.
> 6. Then tell me what to do next, following `docs/TEAM_STATUS.md`. Respect every rule in `CLAUDE.md`,
>    especially secrets, holdout blinding and "every number comes from `results/`".

Read its answers. You must be able to explain the code yourself, because the rules require it.

## Step 2: your machine (Friday morning)

Follow `docs/RUNBOOK.md` §0. Your stack, `.env.stack` and `.env.local` are your own and are never
committed. If a step fails, fix the README so the next person doesn't hit it, then commit.

## Step 3: the holdout (CANCELLED Sat 13:15: no tag by the cutoff. Skip this step; see `TEAM_STATUS.md`)

Follow `docs/RUNBOOK.md` §1 exactly:

1. Write `holdout-schedule.json` **yourself**, outside the repo. Your assistant can check the format, but
   the fault choices should be yours. Include clean windows, faults you expect it to catch, and at least
   one you expect it to miss.
2. `seal.py check`, then `seal.py seal`, then push `experiment/holdout.sha256`.
3. Fill in the decisions in `experiment/PREREGISTRATION.md`, set `thresholds.json`, push, and tag
   `prereg-lock`.
4. Run `canary matrix ... --sealed experiment/holdout.sha256` from the tag.
5. Publish the schedule and results, run `report.py` and `build_site.py`, and write the verdict into the
   README's "How the evaluation was protected" section, including every miss and false alarm.

If Aditya is around and the tag is pushed by about 10:30, you can send him the schedule after the lock and
he can run it instead. Either way is fine.

## Step 4: video (Saturday)

`docs/DEMO.md` is the shot list. `python scripts/demo_video.py` runs the whole terminal part in one take, so
screen-record it with OBS. Every number on screen must exist in `results/`. Upload as **Unlisted**, 1080p,
and check it plays while logged out.

## Step 5: going public and submitting

- **Aditya makes the repo public on Saturday night** (it needs the owner). Before he does, make sure
  everything you want in it is pushed. If he isn't reachable by Sat 22:00, message him: the submission
  needs a public repo.
- Before going public, run `python scripts/secret_scan.py --history`. It must print "clean".
- Submit on Sunday between 13:30 and 14:30 IST: repo URL, video URL, Track 03, both members. Screenshot the
  confirmation. The hard deadline is 20:00.

## If something breaks

| Symptom | Fix |
|---|---|
| `missing settings: CANARY_...` | Run `scripts/bootstrap.py` (fresh stack) or set the `CANARY_*` variables |
| `bootstrap.py`: `.env.local already exists` | You already bootstrapped. To start over: `docker compose --env-file .env.stack down -v`, delete `.env.local`, then `up` and bootstrap again |
| Window waits 5 minutes | Normal when some events were lost: Flagsmith allows one results refresh per 5 minutes |
| `canary status` says stale | The last verdict is over 90 minutes old. Run `python -m canary window` |
| Stack stops answering | Check the API count (`RUNBOOK.md` §0). If the 50,000 limit is hit, start a fresh stack |
| `REFUSED: schedule does not match the sealed hash` | You're running a different file, or it was edited after sealing. Use the exact sealed file |
