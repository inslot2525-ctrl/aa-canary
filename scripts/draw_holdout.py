"""Draw the randomized blind holdout schedule from a public random beacon.

The builder cannot tune for this holdout because the schedule does not exist until after the lock:

1. This script, the fault ranges below, the verifier and the thresholds are committed and tagged
   `holdout-lock` (see experiment/PREREGISTRATION.md, "Randomized holdout").
2. The randomness is drand's default-chain round whose time is at least 10 minutes after the tagged
   commit's time. Nobody can know it in advance, and anyone can check it at api.drand.sh.
3. This script turns that randomness into a schedule. The same randomness always gives the same schedule.

  python scripts/draw_holdout.py fetch            # fetch the beacon round for the lock, save it
  python scripts/draw_holdout.py draw             # write experiment/holdout-random/schedule.json
  python scripts/draw_holdout.py check            # recompute both and compare (for anyone verifying)
"""
import hashlib
import json
import math
import random
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "experiment" / "holdout-random"
BEACON = "https://api.drand.sh"
LOCK_TAG = "holdout-lock"
DELAY_SECONDS = 600

WINDOWS = 18
CLEAN_MIN, CLEAN_SPREAD = 5, 4          # 5 to 8 clean windows
N = 400
ARMS = ("control", "treatment")

# Fault families and their weights. Rates are drawn uniformly from the ranges given.
FAMILIES = [
    ("exposure_loss_one_arm", 2),
    ("exposure_loss_both_arms", 2),
    ("nonconverter_exposure_loss", 2),
    ("conversion_loss_one_arm", 2),
    ("conversion_loss_both_arms", 2),
    ("mixed_exposure_and_conversion", 2),
    ("collector_down", 1),
    ("event_rename", 1),
    ("small_sdk_buffer", 1),
]


def _rate(rng, low, high):
    return round(rng.uniform(low, high), 3)


def _fault(rng, family, index):
    arm = rng.choice(ARMS)
    other = "control" if arm == "treatment" else "treatment"
    name = f"r{index:02d}_{family}"
    if family == "exposure_loss_one_arm":
        return {"name": name, "exposure_loss": {arm: _rate(rng, 0.03, 0.40)}}
    if family == "exposure_loss_both_arms":
        return {"name": name, "exposure_loss": {a: _rate(rng, 0.03, 0.40) for a in ARMS}}
    if family == "nonconverter_exposure_loss":
        return {"name": name, "exposure_loss": {arm: _rate(rng, 0.05, 0.40)}, "loss_only_nonconverters": True}
    if family == "conversion_loss_one_arm":
        return {"name": name, "conversion_loss": {arm: _rate(rng, 0.03, 0.50)}}
    if family == "conversion_loss_both_arms":
        return {"name": name, "conversion_loss": {a: _rate(rng, 0.03, 0.50) for a in ARMS}}
    if family == "mixed_exposure_and_conversion":
        return {"name": name, "exposure_loss": {arm: _rate(rng, 0.03, 0.25)},
                "conversion_loss": {other: _rate(rng, 0.03, 0.25)}}
    if family == "collector_down":
        return {"name": name, "stop_after": _rate(rng, 0.30, 0.95)}
    if family == "event_rename":
        return {"name": name, "event_suffix": rng.choice(["_v2", "_new", ".completed", "-2"])}
    if family == "small_sdk_buffer":
        return {"name": name, "buffer_items": rng.choice([1, 2, 3, 5])}
    raise ValueError(family)


def schedule_from(randomness_hex):
    rng = random.Random(int(hashlib.sha256(randomness_hex.encode()).hexdigest(), 16))
    clean = CLEAN_MIN + rng.randrange(CLEAN_SPREAD)
    names, weights = zip(*FAMILIES)
    windows = []
    for index in range(WINDOWS):
        seed = rng.randrange(100000, 1000000)
        if index < clean:
            windows.append({"fault": "none", "seed": seed})
        else:
            family = rng.choices(names, weights=weights)[0]
            windows.append({"fault": _fault(rng, family, index), "seed": seed, "family": family})
    rng.shuffle(windows)
    return {"_note": "Randomized blind holdout, drawn by scripts/draw_holdout.py from a drand beacon round "
                     "published after the holdout-lock tag. Do not edit.",
            "n": N, "windows": windows}


def _get(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode())


def lock_time():
    out = subprocess.run(["git", "log", "-1", "--format=%ct", LOCK_TAG], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        raise SystemExit(f"tag {LOCK_TAG!r} not found; lock first")
    return int(out.stdout.strip())


def target_round(info, locked_at):
    wanted = locked_at + DELAY_SECONDS
    return max(1, math.ceil((wanted - info["genesis_time"]) / info["period"]) + 1)


def fetch():
    info = _get(f"{BEACON}/info")
    locked_at = lock_time()
    round_number = target_round(info, locked_at)
    beacon = _get(f"{BEACON}/public/{round_number}")
    OUT.mkdir(parents=True, exist_ok=True)
    record = {"lock_tag": LOCK_TAG, "lock_commit_time": locked_at, "delay_seconds": DELAY_SECONDS,
              "chain_info": info, "round": round_number,
              "round_time": info["genesis_time"] + (round_number - 1) * info["period"], "beacon": beacon}
    (OUT / "beacon.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"drand round {round_number}: randomness {beacon['randomness'][:16]}...")


def draw():
    record = json.loads((OUT / "beacon.json").read_text(encoding="utf-8"))
    schedule = schedule_from(record["beacon"]["randomness"])
    (OUT / "schedule.json").write_text(json.dumps(schedule, indent=2), encoding="utf-8")
    clean = sum(1 for w in schedule["windows"] if w["fault"] == "none")
    print(f"schedule written: {len(schedule['windows'])} windows, {clean} clean (contents not printed)")


def check():
    saved = json.loads((OUT / "beacon.json").read_text(encoding="utf-8"))
    info = _get(f"{BEACON}/info")
    assert info["hash"] == saved["chain_info"]["hash"], "different drand chain"
    assert saved["round"] == target_round(info, lock_time()), "round does not follow the rule"
    live = _get(f"{BEACON}/public/{saved['round']}")
    assert live["randomness"] == saved["beacon"]["randomness"], "randomness does not match drand"
    schedule = json.loads((OUT / "schedule.json").read_text(encoding="utf-8"))
    assert schedule == schedule_from(live["randomness"]), "schedule does not match the randomness"
    print("OK: round follows the lock rule, randomness matches drand, schedule matches the randomness")


if __name__ == "__main__":
    {"fetch": fetch, "draw": draw, "check": check}[sys.argv[1] if len(sys.argv) > 1 else "check"]()
