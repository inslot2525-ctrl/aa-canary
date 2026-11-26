"""Check the two Flagsmith behaviours `canary ship` depends on, on a throwaway experiment:
  A. while an experiment is paused, new identities still get both variants;
  B. after End, the rollout can no longer be changed.
Writes results/flagsmith-checks/rollout-order.json.   python scripts/check_rollout_order.py"""
import json
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flagsmith import Flagsmith  # noqa: E402

from canary.config import RESULTS, load_settings  # noqa: E402
from canary.flagsmith_api import Admin, create_experiment, experiment_path, rollout_body  # noqa: E402


def main():
    settings = load_settings()
    admin = Admin(settings.api, api_key=settings.admin_key)
    stamp = datetime.now(timezone.utc).strftime("%m%d%H%M%S")
    ids = create_experiment(admin, settings.project_id, settings.environment_key, f"order_check_{stamp}",
                            f"order_check_event_{stamp}", f"Rollout order check {stamp}", "Behaviour check.")
    path = experiment_path(settings.environment_key, ids["experiment_id"])
    sdk = Flagsmith(environment_key=settings.environment_key, api_url=settings.api + "/")

    def sample(n=60):
        return dict(Counter(str(sdk.get_identity_flags(f"aa-order-{uuid.uuid4().hex[:10]}")
                                .get_flag(ids["flag"]).value) for _ in range(n)))

    report = {"experiment": ids, "running": sample()}
    report["pause_status"] = (admin.post(f"{path}/pause/") or {}).get("status")
    report["paused_new_identities"] = sample()
    admin.patch(f"{path}/rollout/", rollout_body(ids["option_id"], 100))
    report["after_100_percent"] = sample(20)
    report["end_status"] = (admin.post(f"{path}/complete/") or {}).get("status")
    change = admin.patch(f"{path}/rollout/", rollout_body(ids["option_id"], 0), allow=(400, 409))
    report["rollout_change_after_end"] = {"http": change.get("_status", 200) if isinstance(change, dict) else 200,
                                          "body": (change or {}).get("_text", "")[:300]}
    report["A_pause_still_serves_both"] = len(report["paused_new_identities"]) == 2
    report["B_rollout_locked_after_end"] = report["rollout_change_after_end"]["http"] != 200
    out = RESULTS / "flagsmith-checks"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rollout-order.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "experiment"}, indent=2))


if __name__ == "__main__":
    main()
