# Team status and plan

Single source of truth for who does what. Updated **Sat Nov 28, 11:10 IST**.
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

**Missing, and it decides the result:** the sealed holdout (nothing was pushed on Friday), the video,
a public repo, and the submission details.

## Saturday Nov 28 (IST): today

| Time | Om | Aditya (+ Claude) |
|---|---|---|
| **Now-12:30** | **Holdout:** write the schedule alone, `seal.py check`, then `seal.py seal`, then push the hash (`HANDOVER.md` step 3). Decide `confirm_statistical_failures` in the pre-registration, push, **tag `prereg-lock`**, then send the schedule file to Aditya. Ask in Discord how to submit and which form fields there are. | Don't look at the schedule. Prepare the video voice-over and the submission text |
| 12:30-14:15 | Register on the hackathon page if not done. Fresh-machine Quickstart if time allows | **Run the holdout** on Aditya's machine (`RUNBOOK.md` §1 step 4) |
| 14:15-15:30 | Read the results with Aditya | Publish the schedule and results, `report.py`, results page, README verdict |
| **15:30** | **Numbers frozen.** Nothing in `results/` changes after this. | |
| 15:30-17:30 | Rehearse the voice-over | **Record** the terminal take with OBS: `python scripts/demo_video.py` |
| 17:30-21:00 | **Edit the video**: 2:30 max, captions, upload **Unlisted**, check it logged out in 1080p | README read-through as a stranger |
| 21:00-22:30 | Fill the submission form draft | `python scripts/secret_scan.py --history`, then **make the repo public**, then check everything logged out |

**If the tag isn't on GitHub by 13:00:** the holdout is dropped. We submit with the dev results, and the README
says plainly that the holdout didn't run. Video and submission come first.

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
