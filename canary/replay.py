"""canary replay: the fake-win story from saved results, with no Flagsmith server.

Runs the real checks (verify, the winner rule, the flag message) on a Demo Shop record that was
captured from Flagsmith 2.294.0 and saved in results/demo/. Nothing is recomputed by hand.
"""
import json

from . import trust
from .config import DEFAULT_THRESHOLDS, RESULTS, THRESHOLDS_FILE
from .ship import decision_problems
from .verify import verify

FAKE_WIN = "demo1126182618"   # experiment 40: control conversions lost on the way to Flagsmith
RERUN = "demo1126184339"      # experiment 44: the same button on a clean pipeline
DECLARED = {"control": 50.0, "treatment": 50.0}   # demo_shop.py creates 50/50 experiments


def _thresholds():
    thresholds = dict(DEFAULT_THRESHOLDS)
    if THRESHOLDS_FILE.exists():
        thresholds.update({k: v for k, v in json.loads(THRESHOLDS_FILE.read_text(encoding="utf-8")).items()
                           if not k.startswith("_")})
    return thresholds


def _load(run):
    path = RESULTS / "demo" / f"{run}.json"
    if not path.exists():
        raise SystemExit(f"{path} not found: run this from a clone of the repository")
    return json.loads(path.read_text(encoding="utf-8")), path


def _check_line(check):
    return f"  {'PASS' if check['ok'] else 'FAIL'}  {check['check']}"


def replay(winner="treatment", log=print):
    thresholds = _thresholds()
    record, path = _load(FAKE_WIN)
    counted, conversions = record["counted"]["exposures"], record["counted"]["conversions"]
    inference, sent = record["flagsmith_inference"], record["sent"]
    results = {"payload": {"srm_p_value": record.get("flagsmith_srm_p_value")}, "last_error_at": None}
    experiment = record["experiment"]["experiment_id"]

    log(f"Replaying experiment {experiment} from {path.relative_to(RESULTS.parent)} "
        f"(captured from Flagsmith; synthetic, labelled traffic)")
    log(f"Both arms convert at the same true rate: {record['true_rates']}")
    log(f"\nFlagsmith says: {winner} has a {inference[winner]['chance_to_win']:.1%} chance to win")

    log("\n1. Checks on the experiment's own numbers (what a normal gate sees)")
    own = verify(DECLARED, results, counted, conversions, inference, thresholds)
    for check in own["checks"]:
        log(_check_line(check))
    p = own["own_srm_p_value"]
    log(f"  split {counted['control']}/{counted['treatment']} against 50/50: p = {p:.2f}")
    problems = decision_problems(winner, counted, conversions, inference, thresholds)
    log(f"  winner rule (Flagsmith's >95% and 50/5 floor, plus interval clear of zero): "
        + ("met" if not problems else "NOT met: " + "; ".join(problems)))
    log(f"  -> verdict {own['verdict']}: a gate that reads only these numbers would ship it")

    log("\n2. The same experiment, compared against what the app sent (the ledger)")
    full = verify(DECLARED, results, counted, conversions, inference, thresholds, sent=sent)
    for check in full["checks"]:
        log(_check_line(check))
        if check["check"].endswith("reconciliation"):
            for row in check["detail"]:
                log(f"        {row['arm']:9} sent {row['sent']:5}  counted {row['counted']:5}"
                    + ("" if row["ok"] else "  <- lost"))
    message = trust.describe(full["verdict"], full["checks"])
    log(f"  -> {message}")

    rerun, _ = _load(RERUN)
    chance = rerun["flagsmith_inference"][winner]["chance_to_win"]
    log(f"\n3. The same button rerun on a clean pipeline (experiment {rerun['experiment']['experiment_id']}): "
        f"{chance:.1%} chance to win. No winner.")
    log("\nLive version: docker compose up, then python scripts/demo_video.py (see README Quickstart).")
    return 0 if full["verdict"] != "TRUSTED" and own["verdict"] == "TRUSTED" else 1
