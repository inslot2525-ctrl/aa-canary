"""How much loss each check can see: a simulation using aa-canary's own check functions.

For each loss rate and window size, simulate many windows of a 50/50 A/A test (conversion rate 0.2) and
count how often each check fires. Uses canary.stats.srm_p_value and canary.stats.reconcile with the
thresholds in experiment/thresholds.json. Synthetic, offline, no Flagsmith involved.

  python scripts/sensitivity.py            # writes results/sensitivity/sensitivity.json
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from canary.config import DEFAULT_THRESHOLDS, THRESHOLDS_FILE  # noqa: E402
from canary.stats import reconcile, srm_p_value  # noqa: E402

LOSS_RATES = [0.0, 0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20, 0.30]
SIZES = [400, 2000, 10000]
TRIALS = 2000
CONVERSION_RATE = 0.2
SEED = 20261128


def thresholds():
    t = dict(DEFAULT_THRESHOLDS)
    if THRESHOLDS_FILE.exists():
        t.update({k: v for k, v in json.loads(THRESHOLDS_FILE.read_text(encoding="utf-8")).items()
                  if not k.startswith("_")})
    return t


def binomial(rng, n, p):
    return rng.binomialvariate(n, p) if n > 0 and 0 < p < 1 else (n if p >= 1 else 0)


def one_window(rng, n, loss, scenario, t):
    sent_exp = {"control": binomial(rng, n, 0.5)}
    sent_exp["treatment"] = n - sent_exp["control"]
    sent_conv = {arm: binomial(rng, k, CONVERSION_RATE) for arm, k in sent_exp.items()}
    counted_exp, counted_conv = dict(sent_exp), dict(sent_conv)
    if scenario == "exposure_loss_one_arm":
        counted_exp["treatment"] = sent_exp["treatment"] - binomial(rng, sent_exp["treatment"], loss)
    elif scenario == "exposure_loss_both_arms":
        counted_exp = {arm: k - binomial(rng, k, loss) for arm, k in sent_exp.items()}
    elif scenario == "conversion_loss_one_arm":
        counted_conv["control"] = sent_conv["control"] - binomial(rng, sent_conv["control"], loss)
    p = srm_p_value(counted_exp, {"control": 50.0, "treatment": 50.0})
    ratio_fires = p is not None and p < t["srm_alpha"]
    rows = (reconcile(sent_exp, counted_exp, t["exposure_loss_tolerance"], t["over_tolerance"])
            + reconcile(sent_conv, counted_conv, t["conversion_loss_tolerance"], t["over_tolerance"]))
    return ratio_fires, not all(r["ok"] for r in rows)


def main():
    t = thresholds()
    rng = random.Random(SEED)
    out = {"what": "Share of simulated windows in which each check fires, by loss rate and window size. "
                   "50/50 A/A, conversion rate 0.2, aa-canary's own check functions and thresholds. "
                   "Simulation, not Flagsmith data.",
           "trials": TRIALS, "seed": SEED, "thresholds": {k: t[k] for k in (
               "srm_alpha", "exposure_loss_tolerance", "conversion_loss_tolerance", "over_tolerance")},
           "scenarios": {}}
    for scenario in ("exposure_loss_one_arm", "exposure_loss_both_arms", "conversion_loss_one_arm"):
        table = []
        for n in SIZES:
            trials = TRIALS if n <= 2000 else TRIALS // 4
            for loss in LOSS_RATES:
                ratio = recon = 0
                for _ in range(trials):
                    r, c = one_window(rng, n, loss, scenario, t)
                    ratio += r
                    recon += c
                table.append({"identities": n, "loss": loss, "trials": trials,
                              "sample_ratio_fires": round(ratio / trials, 4),
                              "reconciliation_fires": round(recon / trials, 4)})
                print(f"{scenario:24} n={n:5} loss={loss:5.3f}  ratio {ratio / trials:6.1%}  "
                      f"reconciliation {recon / trials:6.1%}", flush=True)
        out["scenarios"][scenario] = table
    path = ROOT / "results" / "sensitivity" / "sensitivity.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
