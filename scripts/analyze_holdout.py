"""Analyse the randomized holdout as pre-registered (experiment/PREREGISTRATION.md, "Randomized holdout").

  python scripts/analyze_holdout.py results/holdout-random experiment/holdout-random/schedule.json

Writes <results>/analysis.json and prints the tables. Reads only; changes nothing.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def clopper_pearson(x, n, alpha=0.05):
    """Exact 95% interval for x successes out of n."""
    if n == 0:
        return None, None

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            if f(mid):
                hi = mid
            else:
                lo = mid
        return (lo + hi) / 2

    lower = 0.0 if x == 0 else solve(lambda p: 1 - binom_cdf(x - 1, n, p) >= alpha / 2)
    upper = 1.0 if x == n else solve(lambda p: binom_cdf(x, n, p) <= alpha / 2)
    return round(lower, 4), round(upper, 4)


def main():
    folder, schedule_path = Path(sys.argv[1]), Path(sys.argv[2])
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    records = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("w*.json")]
    records = sorted((r for r in records if not r.get("is_confirmation")), key=lambda r: r["slot"])
    if len(records) != len(schedule["windows"]):
        raise SystemExit(f"{len(records)} of {len(schedule['windows'])} windows have run; analyse at the end")

    rows, families = [], defaultdict(lambda: {"windows": 0, "flagged": 0})
    for r in records:
        entry = schedule["windows"][r["slot"]]
        clean = entry["fault"] == "none"
        family = "clean" if clean else entry["family"]
        dropped = (r["sent"].get("fault_dropped") or {})
        removed = sum(sum(arms.values()) for arms in dropped.values())
        flagged = r["verdict"] != "TRUSTED"
        families[family]["windows"] += 1
        families[family]["flagged"] += flagged
        rows.append({"slot": r["slot"], "window": r["window"], "family": family,
                     "fault": entry["fault"], "verdict": r["verdict"], "failed": r["failed"],
                     "events_removed_by_fault": dropped, "events_removed_total": removed,
                     "sdk_dropped_events": r["sent"].get("sdk_dropped_events"),
                     "sent": {"exposures": r["sent"]["exposures"], "conversions": r["sent"]["conversions"]},
                     "counted": r["counted"]})

    faulty = [row for row in rows if row["family"] != "clean"]
    clean = [row for row in rows if row["family"] == "clean"]
    detected = sum(row["verdict"] != "TRUSTED" for row in faulty)
    false_alarms = sum(row["verdict"] != "TRUSTED" for row in clean)
    loss_families = {"exposure_loss_one_arm", "exposure_loss_both_arms", "nonconverter_exposure_loss",
                     "conversion_loss_one_arm", "conversion_loss_both_arms", "mixed_exposure_and_conversion",
                     "collector_down"}
    nothing_removed = [row["slot"] for row in faulty
                       if row["family"] in loss_families and row["events_removed_total"] == 0]
    analysis = {
        "protocol": "experiment/PREREGISTRATION.md, Randomized holdout",
        "schedule": str(schedule_path).replace("\\", "/"),
        "primary": {
            "detection": {"detected": detected, "faulty_windows": len(faulty),
                          "rate": round(detected / len(faulty), 4) if faulty else None,
                          "ci95": clopper_pearson(detected, len(faulty))},
            "false_alarms": {"flagged": false_alarms, "clean_windows": len(clean),
                             "rate": round(false_alarms / len(clean), 4) if clean else None,
                             "ci95": clopper_pearson(false_alarms, len(clean))},
        },
        "by_family": dict(families),
        "loss_windows_where_the_fault_removed_nothing": nothing_removed,
        "rows": rows,
    }
    (folder / "analysis.json").write_text(json.dumps(analysis, indent=2), encoding="utf-8")

    print(f"{'slot':>4}  {'family':32} {'removed':>7}  {'verdict':10} failed")
    for row in rows:
        print(f"{row['slot']:>4}  {row['family']:32} {row['events_removed_total']:>7}  {row['verdict']:10} "
              f"{', '.join(row['failed'])}")
    d, f = analysis["primary"]["detection"], analysis["primary"]["false_alarms"]
    print(f"\ndetected {d['detected']}/{d['faulty_windows']} (95% CI {d['ci95']}); "
          f"false alarms {f['flagged']}/{f['clean_windows']} (95% CI {f['ci95']})")
    if nothing_removed:
        print(f"loss-type windows where the fault removed no events: slots {nothing_removed}")


if __name__ == "__main__":
    main()
