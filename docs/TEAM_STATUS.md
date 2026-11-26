# Team status and plan

Single source of truth for who does what. Updated Fri Nov 27, 00:30 IST.
Deadline: **Sun Nov 29, 20:00 IST**. Our target: submitted by **Sun 14:30**.
All commands are in [`RUNBOOK.md`](RUNBOOK.md).

> **Om: start with [`HANDOVER.md`](HANDOVER.md).** It has the prompt for your Claude to study the project first,
> and everything you need if Aditya isn't reachable.

## Where we are

**Built and pushed (CI green):**

- A/A canary on self-hosted Flagsmith 2.294.0, with fault injection and the verifier (sent-vs-counted
  reconciliation, our own sample-ratio check, the A/A check, data present)
- A trust flag in Flagsmith, and `canary ship`, which refuses when the canary is red, missing or stale. It also
  refuses an experiment that collected data while the canary was red, even after the fix, and applies
  Flagsmith's documented winner rule (over 95%, interval clear of zero, 50 identities and 5 conversions per arm).
- Docker service, GitHub Action deploy gate, results page, readable `canary verify`
- Holdout tooling: `scripts/seal.py`, and the sealed-hash check in `canary matrix`
- One-take video script, `scripts/demo_video.py`, tested end to end
- `pip install` gives a `canary` command; `canary init` adopts an existing Flagsmith project
- 23 offline tests, a secret-scan hook, and CI

**Results so far (all in `results/`):**

| What | Result |
|---|---|
| Hero demo | A do-nothing button got a **99.3%** chance to win in Flagsmith. The split looked healthy (p = 0.21). 23 of 94 control conversions were lost. Only reconciliation catches it, and the gate refuses it. |
| After the fix | The old experiment is still refused. The rerun on the clean pipeline shows no winner (6.6%). |
| Dev fault sweep | **7/7** faults flagged; re-check after a code change: 3/3 |
| Clean windows | **2/20** false alarms, both from statistical checks. Reconciliation never misfired. |
| Flagsmith's docs | Their A/A guide says one clean A/A run "does not buy you permanent trust". The canary runs continuously. Their docs suggest `max_buffer_items=1` for short scripts; under rapid traffic it lost all 74 conversions in our test (`docs/FLAGSMITH_NOTES.md`). |
| Competitors | About 11 entries do "don't ship a bad experiment". None counts what was sent. See the scan in the team chat. |

**Missing, and it decides the result:** the sealed holdout, the video, a public repo, and the submission.

## Friday Nov 27 (IST)

Aditya's Claude Code access ends at **13:30**. Anything that needs Claude has to happen before then.

| Time | Om | Aditya (+ Claude until 13:30) |
|---|---|---|
| 08:00-09:00 | Register on the hackathon page. Ask in Discord where and how to submit. Fresh-machine Quickstart (`RUNBOOK.md` §0). Post every step that broke. | Fix anything from Om's Quickstart report |
| 09:00-10:00 | **Write the holdout schedule alone** (`RUNBOOK.md` §1 step 1). `seal.py check`, then `seal.py seal`, then push `experiment/holdout.sha256`. | Don't look at the schedule. Review the pre-registration wording |
| 10:00-10:30 | Finish `PREREGISTRATION.md` (decisions 1-3) and `thresholds.json`, push, then **tag `prereg-lock`**. After the tag is on GitHub, send the schedule file to Aditya. | Confirm the tag: `git ls-remote --tags origin` |
| 10:30-12:15 | Dashboard check and the stopped-Flagsmith check (`OM_TASKS.md` items 7-8), with screenshots | **Run the holdout** on Aditya's machine: `RUNBOOK.md` §1 step 4, about 6 min per window |
| 12:15-13:15 | Read the holdout results with Aditya | Steps 5-6: publish the schedule and results, `report.py`, results page, README verdict (with Claude) |
| 13:15-13:30 | | Last fixes before access ends |
| 14:00-18:00 | Rehearse `scripts/demo_video.py`, then the video voice-over script | Record the terminal take with OBS: `python scripts/demo_video.py` |
| 18:00-22:00 | Video edit v0 | README read-through as a stranger: every number traced to `results/` |

**If the holdout isn't sealed by 10:00:** Om seals it as soon as possible and runs it on Om's own machine
(`RUNBOOK.md` §1). Aditya can't help with the analysis through Claude after 13:30. That's fine, because
`report.py` prints everything.

## Saturday Nov 28

| Time | Om | Aditya |
|---|---|---|
| Morning | Video v1: voice, captions, 2:30 max, **Unlisted** upload | Fixes only. Final README pass |
| 16:00 | **Numbers frozen.** Nothing in `results/` changes after this. | |
| Evening | Check the video while logged out, in 1080p | `python scripts/secret_scan.py --history`, then **make the repo public** and check it logged out |

## Sunday Nov 29

| Time | Both |
|---|---|
| 08:00-12:00 | Broken links only. Final video only if it's clearly better |
| 13:30-14:30 | **Submit** (repo URL, video URL, Track 03, both members), and screenshot the confirmation |
| Until 20:00 | Standby |

## Rules we keep

- The holdout schedule is seen only by its author until `prereg-lock` is on GitHub.
- After the lock, thresholds and verifier code don't change. Anything that must change goes under "Deviations".
- Every number in the README and video exists in `results/`. Say "no fault detected in the tested paths", never "proves".
- Never commit `.env*` files. If a secret leaks, rotate it and don't rewrite history.
- Credit Flagsmith draft PR #8798 for the SRM issue. Don't present `srm_p_value: null` as our discovery.
