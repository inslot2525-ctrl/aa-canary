# Team status and plan

Single source of truth for who does what. Updated **Sat Nov 28, 13:20 IST**.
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
  a winner rule: Flagsmith's "winning" verdict (over 95%) and data floor (50 identities, 5 conversions per arm),
  plus our own stricter check that the interval clears zero.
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

> **13:15 update: the teammate holdout is dropped** (replaced by the randomized holdout, see Sunday). No `prereg-lock` tag reached GitHub by the cutoff. The README,
> pre-registration and video script now say plainly that it didn't run. **Om: don't push a holdout hash or tag
> now**; a late one can't be checked as blind. Everything below that mentions the holdout is cancelled.

**Missing, and it decides the result:** the video, a public repo, and the submission details.

## Saturday Nov 28 (IST): today

| Time | Om | Aditya (+ Claude) |
|---|---|---|
| **Now-15:00** | Ask in Discord how to submit and which form fields there are. Register on the hackathon page if not done. Read `docs/DEMO.md` | **Record** the terminal take with OBS: `python scripts/demo_video.py --experiment 40` |
| 15:00-17:30 | Fresh-machine Quickstart from the README if time allows; report anything that breaks | Record the voice-over from `docs/DEMO.md`; rebuild the results page |
| 17:30-21:00 | **Edit the video**: 2:30 max, captions, upload **Unlisted**, check it logged out in 1080p | README read-through as a stranger |
| 21:00-22:30 | Fill the submission form draft (`SUBMISSION_DRAFT.md`, shared by Aditya) | `python scripts/secret_scan.py --history`, then **make the repo public**, turn on Pages from `/site`, then check everything logged out |

The holdout was dropped at 13:15 (no tag by the cutoff), as planned. Video and submission come first.

**Small finishing touches (each takes minutes):**
- When the video is uploaded, put the link on the README's first screen, right under the tagline:
  `**[Watch the 2:30 demo](https://youtu.be/...)**`. Most readers watch before they read.
- After making the repo public: Settings, Pages, deploy from `main` `/site`, then put the Pages URL in the repo's
  About box (website field). The description and topics are already set.
- Sunday morning, after the last change: tag a release `v1.0.0` with a two-line note, so the repo reads as finished.

## Sunday Nov 29 (updated 11:45 IST)

**Done since Saturday evening:** randomized blind holdout locked (tag `holdout-lock`) and drawn from public
randomness (drand round 6681390); sensitivity curve in the README; plain-English verdict in the flag;
`canary replay`; webhook alerts tested; Flagsmith CLI gate tested; measured running cost. Fresh-clone check,
history secret scan and CI all pass.

| Time | Who | What |
|---|---|---|
| Done 11:45 | Claude | Holdout finished: **12 of 12 faulty windows flagged, 0 of 6 clean** (`results/holdout-random/`). README, results page, pre-registration Deviations updated |
| **12:00** | | **Numbers frozen.** Nothing in `results/` changes after this |
| 12:00-14:00 | **Om** | **Voice-over only**: read the script in `docs/DEMO.md`, send 7 audio files to Aditya by 14:00 |
| 12:00-14:30 | Claude | Screen footage from a real demo run, edit, final render with Om's audio |
| 12:00-13:00 | Aditya | **Make the repo public**, turn on Pages from `/site`, check everything logged out |
| 14:30-15:30 | Aditya | Upload Unlisted, add the video link to the README, **submit** (repo URL, video URL, Track 03, both members), screenshot the confirmation |
| Until 20:00 | Both | Standby. No changes to `results/` |

## Rules we keep

- The only holdout result is the randomized one (`results/holdout-random/`). The teammate holdout never ran; never claim a result for it.
- Every number in the README and video exists in `results/`. Say "no fault detected in the tested paths", never "proves".
- Never commit `.env*` files. If a secret leaks, rotate it and don't rewrite history.
- Credit Flagsmith draft PR #8798 for the SRM issue. Don't present `srm_p_value: null` as our discovery.
