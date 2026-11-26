"""Seal and verify the holdout schedule.

  python scripts/seal.py check  PATH   validate a schedule (prints nothing about its contents)
  python scripts/seal.py seal   PATH   validate, then write experiment/holdout.sha256
  python scripts/seal.py verify PATH   compare PATH with the committed hash

The hash is over the file's exact bytes. Keep the schedule outside the repo
until the holdout run has finished, then copy it to experiment/holdout-schedule.json
(git keeps holdout* files byte-for-byte, see .gitattributes).
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from canary.faults import get_fault  # noqa: E402

HASH_FILE = ROOT / "experiment" / "holdout.sha256"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(path):
    try:
        schedule = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        sys.exit(f"cannot read schedule: {error}")
    windows = schedule.get("windows")
    if not isinstance(windows, list) or not windows:
        sys.exit("schedule needs a non-empty 'windows' list")
    seeds = []
    clean = 0
    for i, entry in enumerate(windows):
        if "fault" not in entry or "seed" not in entry:
            sys.exit(f"window {i}: needs 'fault' and 'seed'")
        fault = get_fault(entry["fault"])  # exits with a message on a bad spec
        clean += fault.name == "none" or (isinstance(entry["fault"], dict) and len(set(entry["fault"]) - {"name", "description"}) == 0)
        seeds.append(entry["seed"])
    if len(set(seeds)) != len(seeds):
        sys.exit("seeds must be unique")
    n = schedule.get("n", 400)
    # Only counts are printed, so the builder can watch this without learning the faults.
    print(f"valid: {len(windows)} windows, {clean} clean, {len(windows) - clean} faulty, n={n}")
    print(f"expected time: about {len(windows) * 6} minutes; API calls: about {len(windows) * (n + 50)}")
    return schedule


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "seal", "verify"):
        sys.exit(__doc__)
    action, path = sys.argv[1], sys.argv[2]
    if action in ("check", "seal"):
        check(path)
    if action == "seal":
        HASH_FILE.write_text(f"{digest(path)}  holdout-schedule.json\n", encoding="utf-8")
        print(f"wrote {HASH_FILE.relative_to(ROOT)}. Commit and push it now, before running anything:")
        print("  git add experiment/holdout.sha256 && git commit -m \"Seal holdout schedule\" && git push")
    if action == "verify":
        if not HASH_FILE.exists():
            sys.exit("no experiment/holdout.sha256 committed")
        expected = HASH_FILE.read_text(encoding="utf-8").split()[0].lstrip("\\").lower()
        actual = digest(path)
        if actual != expected:
            sys.exit(f"MISMATCH: {path} is not the sealed schedule ({actual[:12]}... != {expected[:12]}...)")
        print("verified: schedule matches the sealed hash")


if __name__ == "__main__":
    main()
