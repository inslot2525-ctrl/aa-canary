"""Ship an experiment winner, but only through the canary gate.

Order is fixed, because on Flagsmith 2.294.0 Pause does not stop serving and a
rollout cannot be changed after End:
  1. read the trust flag (fail closed)       2. verify the target experiment itself
  3. Pause    4. set the winner to 100%      5. confirm new identities get it
  6. End
"""
import uuid

from flagsmith import Flagsmith

from . import trust
from .flagsmith_api import (Admin, counts_from_results, declared_split, experiment_path, get_experiment,
                            read_results, rollout_body)
from .verify import verify

REFUSED = 2


def _winner_option(experiment, winner):
    options = (experiment.get("feature") or {}).get("multivariate_options") or []
    for option in options:
        value = next((option.get(k) for k in ("string_value", "integer_value", "boolean_value")
                      if option.get(k) is not None), None)
        if str(value) == winner:
            return option["id"], 100
    if winner == "control" and len(options) == 1:
        return options[0]["id"], 0
    raise SystemExit(f"winner {winner!r} is not a variant of this experiment")


def decision_problems(winner, counted, conversions, inference, thresholds):
    """Rule for shipping a winner. Keeping control needs no evidence.

    From Flagsmith's statistics docs: "winning" means over 95% chance to win, and results show only once every
    arm has 50 identities and 5 conversions. Our own stricter addition: the 95% credible interval clears zero.
    """
    if winner is None or winner == "control":
        return []
    problems = []
    for arm in sorted(set(counted) | {"control", winner}):
        n, c = counted.get(arm, 0), conversions.get(arm, 0)
        if n < thresholds["min_identities_per_arm"] or c < thresholds["min_conversions_per_arm"]:
            problems.append(f"{arm} has {n} identities and {c} conversions (needs "
                            f"{thresholds['min_identities_per_arm']} and {thresholds['min_conversions_per_arm']})")
    stats = (inference or {}).get(winner) or {}
    chance, low = stats.get("chance_to_win"), stats.get("ci_low")
    if chance is None or chance <= thresholds["winner_chance_to_win"]:
        problems.append(f"{winner} has {'no' if chance is None else f'{chance:.1%}'} chance to win "
                        f"(needs over {thresholds['winner_chance_to_win']:.0%})")
    if low is None or low <= 0:
        problems.append(f"{winner}'s credible interval does not clear zero (low end {low})")
    return problems


def gate(settings, experiment_id, log=print, winner=None):
    """Return (allowed, reasons, details) without changing anything."""
    admin = Admin(settings.api, api_key=settings.admin_key)
    reasons = []
    trusted, why, document = trust.read(settings)
    log(f"canary: {why}")
    if not trusted:
        reasons.append(why)
    experiment = get_experiment(admin, settings.environment_key, experiment_id)
    results = read_results(admin, settings.environment_key, experiment_id)
    counted, conversions, inference = counts_from_results(results)
    declared = declared_split(experiment)
    own = verify(declared, results, counted, conversions, inference, settings.thresholds)
    sample = next(c for c in own["checks"] if c["check"] == "sample_ratio")["detail"]
    log(f"experiment {experiment_id}: declared {declared}, counted {counted}, "
        f"our SRM p={sample['p_value']}, Flagsmith SRM p={sample['flagsmith_srm_p_value']}")
    if own["verdict"] != "TRUSTED":
        reasons.append(f"experiment {experiment_id} failed: {', '.join(own['failed'])}")
    problems = decision_problems(winner, counted, conversions, inference, settings.thresholds)
    if problems:
        reasons.append(f"not a winner by Flagsmith's own rule: {'; '.join(problems)}")
    if trust.tainted_by_red_canary(experiment.get("started_at"), document):
        reasons.append(f"experiment {experiment_id} started {experiment.get('started_at')} and was collecting data "
                       f"while the canary was red (last red {document.get('last_untrusted_at')}); rerun it")
    return not reasons, reasons, {"experiment": experiment, "canary": document, "own": own,
                                  "inference": inference, "conversions": conversions,
                                  "decision_problems": problems}


def ship(settings, experiment_id, winner, dry_run=False, log=print):
    allowed, reasons, details = gate(settings, experiment_id, log=log, winner=winner)
    if not allowed:
        log("REFUSED: " + "; ".join(reasons))
        return REFUSED
    if dry_run:
        log(f"ALLOWED (dry run): would ship {winner!r} for experiment {experiment_id}")
        return 0
    admin = Admin(settings.api, api_key=settings.admin_key)
    experiment = details["experiment"]
    path = experiment_path(settings.environment_key, experiment_id)
    option_id, share = _winner_option(experiment, winner)
    status = (admin.post(f"{path}/pause/") or {}).get("status")
    log(f"paused ({status}). Pause does not stop serving, so stop new sessions before this step.")
    admin.patch(f"{path}/rollout/", rollout_body(option_id, share))
    log(f"rollout set: {winner} at 100%")
    sdk = Flagsmith(environment_key=settings.environment_key, api_url=settings.api + "/")
    flag = experiment["feature"]["name"]
    probe = [str(sdk.get_identity_flags(f"ship-check-{uuid.uuid4().hex[:12]}").get_flag(flag).value)
             for _ in range(20)]
    if any(v != winner for v in probe):
        log(f"STOPPED before End: new identities got {sorted(set(probe))}, expected only {winner!r}")
        return REFUSED
    log("20/20 new identities get the winner")
    status = (admin.post(f"{path}/complete/") or {}).get("status")
    log(f"experiment ended ({status}). Shipped {winner!r}.")
    return 0
