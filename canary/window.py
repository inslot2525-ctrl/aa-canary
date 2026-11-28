"""One canary window: a fresh A/A experiment, known traffic, a verdict.

Each window uses a new flag, metric and experiment, and new identities, so
windows cannot contaminate each other.
"""
import json
import time
from datetime import datetime, timezone

from . import trust
from .config import RESULTS
from .faults import get_fault
from .flagsmith_api import (Admin, counts_from_results, create_experiment, declared_split,
                            experiment_path, get_experiment, refresh_results)
from .traffic import run_traffic
from .verify import verify

INGEST_GRACE_SECONDS = 60
# Checks that can fail by chance on a healthy pipeline. Reconciliation and missing data cannot.
STATISTICAL_CHECKS = {"sample_ratio", "aa_no_winner"}


def needs_confirmation(failed, thresholds):
    return (bool(thresholds.get("confirm_statistical_failures")) and bool(failed)
            and set(failed) <= STATISTICAL_CHECKS)


def new_window_id():
    return datetime.now(timezone.utc).strftime("w%Y%m%d%H%M%S")


def run_window(settings, fault_name="none", n=400, seed=1, conversion_rate=0.2, publish=True,
               out_dir=None, window_id=None, log=print, confirming=False):
    fault = get_fault(fault_name)
    admin = Admin(settings.api, api_key=settings.admin_key)
    window_id = window_id or new_window_id()
    out_dir = out_dir or RESULTS / "dev"
    out_dir.mkdir(parents=True, exist_ok=True)
    flag, event = f"aa_canary_{window_id}", f"aa_convert_{window_id}"
    log(f"window {window_id}: creating A/A experiment {flag}")
    ids = create_experiment(admin, settings.project_id, settings.environment_key, flag, event,
                            title=f"aa-canary {window_id}",
                            hypothesis="A/A canary: both arms are identical, so no difference is expected.")

    log(f"window {window_id}: sending {n} known identities")
    sent = run_traffic(settings.environment_key, settings.api + "/", settings.events_url, flag, event,
                       window_id, n, conversion_rate, fault, seed,
                       ledger_path=out_dir / f"{window_id}.ledger.jsonl", log=log)
    log(f"window {window_id}: sent {sent['exposures']} exposures, {sent['conversions']} conversions")
    time.sleep(INGEST_GRACE_SECONDS)

    results = refresh_results(admin, settings.environment_key, ids["experiment_id"],
                              want_exposures=sum(sent["exposures"].values()), attempts=2, log=log)
    experiment = get_experiment(admin, settings.environment_key, ids["experiment_id"])
    declared = declared_split(experiment)
    counted, counted_conv, inference = counts_from_results(results)
    outcome = verify(declared, results, counted, counted_conv, inference, settings.thresholds,
                     sent=sent, aa=True)
    admin.post(f"{experiment_path(settings.environment_key, ids['experiment_id'])}/complete/", allow=(400,))

    record = {
        "window": window_id,
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fault": fault_name if isinstance(fault_name, (str, dict)) else fault.name,
        "seed": seed,
        "identities": n,
        "conversion_rate": conversion_rate,
        "experiment": ids,
        "declared_split": declared,
        "sent": sent,
        "counted": {"exposures": counted, "conversions": counted_conv},
        "flagsmith": {"srm_p_value": outcome["flagsmith_srm_p_value"], "inference": inference,
                      "as_of": (results or {}).get("as_of"), "last_error_at": (results or {}).get("last_error_at")},
        "verdict": outcome["verdict"],
        "failed": outcome["failed"],
        "checks": outcome["checks"],
        "thresholds": settings.thresholds,
        "is_confirmation": confirming,
    }
    if not confirming and needs_confirmation(outcome["failed"], settings.thresholds):
        # A statistics-only failure on its own is often chance. Run one fresh window through the
        # same pipeline; the canary turns red only if that one fails too.
        log(f"window {window_id}: only {', '.join(outcome['failed'])} failed; running one confirmation window")
        follow = run_window(settings, fault_name=fault_name, n=n, seed=seed + 100000,
                            conversion_rate=conversion_rate, publish=False, out_dir=out_dir,
                            window_id=window_id + "c", log=log, confirming=True)
        record["confirmation"] = {"window": follow["window"], "verdict": follow["verdict"],
                                  "failed": follow["failed"]}
        record["first_verdict"] = record["verdict"]
        if follow["verdict"] == "TRUSTED":
            record["verdict"], record["failed"] = "TRUSTED", []
        else:
            record["failed"] = sorted(set(record["failed"]) | set(follow["failed"]))
    (out_dir / f"{window_id}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if publish:
        trust.publish(admin, settings, record["verdict"], window_id,
                      {"failed": record["failed"], "own_srm_p_value": outcome["own_srm_p_value"]},
                      message=trust.describe(record["verdict"], outcome["checks"]))
        log(f"window {window_id}: trust flag updated")
    return record
