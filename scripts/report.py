"""Summarise a matrix run: verdict per window, detection and false-alarm rates,
and which checks fired for each fault.   python scripts/report.py results/<name>
Writes <dir>/summary.json and prints a table."""
import json
import sys
from collections import defaultdict
from pathlib import Path


def fault_label(fault):
    return fault if isinstance(fault, str) else fault.get("name", "custom")


def is_clean(fault):
    if isinstance(fault, str):
        return fault == "none"
    keys = set(fault) - {"name", "description"}
    return not keys


def main():
    folder = Path(sys.argv[1])
    records = sorted((r for r in (json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("w*.json"))
                      if not r.get("is_confirmation")),  # confirmations are reported inside their window
                     key=lambda r: r.get("slot", 0))
    rows, by_fault = [], defaultdict(lambda: {"windows": 0, "flagged": 0, "checks": defaultdict(int)})
    clean = flagged_clean = faulty = caught = 0
    for r in records:
        label = fault_label(r["fault"])
        flagged = r["verdict"] != "TRUSTED"
        if is_clean(r["fault"]):
            clean += 1
            flagged_clean += flagged
        else:
            faulty += 1
            caught += flagged
        entry = by_fault[label]
        entry["windows"] += 1
        entry["flagged"] += flagged
        for name in r["failed"]:
            entry["checks"][name] += 1
        sample = next((c["detail"] for c in r["checks"] if c["check"] == "sample_ratio"), {})
        rows.append({"slot": r.get("slot"), "window": r["window"], "fault": label, "verdict": r["verdict"],
                     "failed": r["failed"], "sent": r["sent"]["exposures"], "counted": r["counted"]["exposures"],
                     "own_srm_p": sample.get("p_value"), "flagsmith_srm_p": sample.get("flagsmith_srm_p_value"),
                     "chance_to_win": ((r["flagsmith"].get("inference") or {}).get("treatment") or {}).get("chance_to_win")})
    summary = {
        "windows": len(records),
        "clean_windows": clean, "false_alarms": flagged_clean,
        "faulty_windows": faulty, "detected": caught,
        "by_fault": {k: {**v, "checks": dict(v["checks"])} for k, v in by_fault.items()},
        "rows": rows,
    }
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"{'slot':>4}  {'fault':20} {'verdict':10} {'sent':>22} {'counted':>22}  failed")
    for row in rows:
        print(f"{row['slot'] if row['slot'] is not None else '-':>4}  {row['fault']:20} {row['verdict']:10} "
              f"{json.dumps(row['sent'], sort_keys=True):>22} {json.dumps(row['counted'], sort_keys=True):>22}  "
              f"{', '.join(row['failed'])}")
    print(f"\nfaulty windows flagged: {caught}/{faulty}   clean windows flagged (false alarms): {flagged_clean}/{clean}")


if __name__ == "__main__":
    main()
