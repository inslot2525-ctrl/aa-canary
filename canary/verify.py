"""verify_experiment: decide whether an experiment's data can be trusted.

Inputs are independent of each other on purpose:
  * the split the experiment declares (from its rollout settings),
  * what Flagsmith counted (results payload),
  * what the application says it sent (the canary's ledger), when available.

Checks, each pass/fail:
  results_available        Flagsmith returned a computed result with no error
  sample_ratio             counted arms match the declared split (chi-square, our own)
  exposure_reconciliation  counted identities per arm match the identities sent
  conversion_reconciliation counted conversions per arm match the conversions sent
  aa_no_winner             (A/A only) Flagsmith does not report a confident winner

A verdict is TRUSTED only if every applicable check passes. Missing data is
never treated as a pass.
"""
from .stats import reconcile, srm_p_value


def _check(name, ok, detail, blocking=True):
    return {"check": name, "ok": bool(ok), "blocking": blocking, "detail": detail}


def verify(declared, results, counted, counted_conversions, inference, thresholds, sent=None, aa=False):
    checks = []
    payload = (results or {}).get("payload")
    error_at = (results or {}).get("last_error_at")
    has_data = payload is not None and not error_at and sum(counted.values()) > 0
    checks.append(_check("results_available", has_data,
                         {"as_of": (results or {}).get("as_of"), "last_error_at": error_at,
                          "identities_counted": sum(counted.values())}))

    own_p = srm_p_value(counted, declared) if has_data else None
    flagsmith_p = (payload or {}).get("srm_p_value")
    srm_min = thresholds.get("srm_min_identities", 0)
    too_few = has_data and sum(counted.values()) < srm_min
    checks.append(_check(
        "sample_ratio",
        too_few or (own_p is not None and own_p >= thresholds["srm_alpha"]),
        {"declared_split": declared, "counted": counted, "p_value": own_p,
         "alpha": thresholds["srm_alpha"], "flagsmith_srm_p_value": flagsmith_p,
         "not_checked": f"fewer than {srm_min} identities" if too_few else None},
        blocking=not too_few))

    if sent is not None:
        rows = reconcile(sent.get("exposures", {}), counted,
                         thresholds["exposure_loss_tolerance"], thresholds["over_tolerance"])
        checks.append(_check("exposure_reconciliation", all(r["ok"] for r in rows), rows))
        sent_conv = sent.get("conversions", {})
        conv_rows = reconcile(sent_conv, counted_conversions,
                              thresholds["conversion_loss_tolerance"], thresholds["over_tolerance"])
        checks.append(_check("conversion_reconciliation", all(r["ok"] for r in conv_rows), conv_rows))

    if aa:
        chances = {arm: v.get("chance_to_win") for arm, v in (inference or {}).items()
                   if isinstance(v, dict)}
        low, high = thresholds["aa_chance_to_win_low"], thresholds["aa_chance_to_win_high"]
        confident = {a: c for a, c in chances.items() if c is not None and not (low <= c <= high)}
        checks.append(_check("aa_no_winner", has_data and not confident,
                             {"chance_to_win": chances, "allowed": [low, high]}))

    failed = [c["check"] for c in checks if c["blocking"] and not c["ok"]]
    if not has_data:
        verdict = "NO_DATA"
    else:
        verdict = "TRUSTED" if not failed else "UNTRUSTED"
    return {"verdict": verdict, "failed": failed, "checks": checks,
            "own_srm_p_value": own_p, "flagsmith_srm_p_value": flagsmith_p}
