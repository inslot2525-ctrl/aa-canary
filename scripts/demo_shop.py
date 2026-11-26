"""Demo Shop: a product experiment running on the same pipeline as the canary.

Used for the demo. The "new checkout button" has NO real effect by default
(both arms convert at 10%). With a broken pipeline (`--fault nonconverter_loss`)
Flagsmith reports a confident treatment win anyway, and `canary ship` refuses
it. Traffic is synthetic and labelled; identities start with `aa-demo`.

  python scripts/demo_shop.py --fault nonconverter_loss     # biased run
  python scripts/demo_shop.py                               # clean run
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from canary.config import RESULTS, load_settings  # noqa: E402
from canary.faults import get_fault  # noqa: E402
from canary.flagsmith_api import Admin, counts_from_results, create_experiment, refresh_results  # noqa: E402
from canary.traffic import run_traffic  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fault", default="none")
    parser.add_argument("--n", type=int, default=1000)
    parser.add_argument("--control-rate", type=float, default=0.10)
    parser.add_argument("--treatment-rate", type=float, default=0.10)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    settings = load_settings()
    admin = Admin(settings.api, api_key=settings.admin_key)
    stamp = datetime.now(timezone.utc).strftime("%m%d%H%M%S")
    run_id = f"demo{stamp}"
    flag, event = f"checkout_button_{stamp}", f"checkout_completed_{stamp}"
    ids = create_experiment(admin, settings.project_id, settings.environment_key, flag, event,
                            title=f"New checkout button ({stamp})",
                            hypothesis="The new checkout button increases completed checkouts.")
    print(f"experiment {ids['experiment_id']}: {flag}")
    sent = run_traffic(settings.environment_key, settings.api + "/", settings.events_url, flag, event,
                       run_id, args.n, {"control": args.control_rate, "treatment": args.treatment_rate},
                       get_fault(args.fault), args.seed)
    print(f"sent {sent['exposures']} exposures, {sent['conversions']} conversions")
    time.sleep(60)
    results = refresh_results(admin, settings.environment_key, ids["experiment_id"], attempts=1)
    counted, conversions, inference = counts_from_results(results)
    chance = (inference.get("treatment") or {}).get("chance_to_win")
    print(f"Flagsmith counted {counted}, conversions {conversions}")
    print(f"Flagsmith chance that treatment wins: {chance if chance is None else round(chance, 4)}")
    print(f"Flagsmith srm_p_value: {((results or {}).get('payload') or {}).get('srm_p_value')}")
    out = RESULTS / "demo"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{run_id}.json").write_text(json.dumps({
        "run": run_id, "fault": args.fault, "true_rates": {"control": args.control_rate,
                                                           "treatment": args.treatment_rate},
        "experiment": ids, "sent": sent, "counted": {"exposures": counted, "conversions": conversions},
        "flagsmith_inference": inference,
        "flagsmith_srm_p_value": ((results or {}).get("payload") or {}).get("srm_p_value"),
    }, indent=2), encoding="utf-8")
    print(f"next: python -m canary ship --experiment {ids['experiment_id']} --winner treatment --dry-run")


if __name__ == "__main__":
    main()
