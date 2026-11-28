"""The trust flag: the canary's verdict, stored in Flagsmith itself.

The canary writes its latest verdict to a boolean flag (enabled = trusted) whose
value is a small JSON document. Anything that ships experiment winners reads the
flag through the normal Flagsmith SDK and must refuse when it is off, missing,
unreadable or stale. Every failure mode closes the gate.
"""
import json
from datetime import datetime, timezone

from flagsmith import Flagsmith

from .flagsmith_api import environment_feature_state, find_feature, set_feature_state


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _current_document(admin, settings, feature_id):
    state = environment_feature_state(admin, settings.environment_key, feature_id)
    try:
        return json.loads((state or {}).get("feature_state_value") or "{}")
    except (TypeError, ValueError):
        return {}


RED_ADVICE = "Don't ship experiment winners until it is green."


def describe(verdict, checks=(), error=None):
    """One plain-English line for the flag value, the dashboard, CLI output and webhook alerts."""
    if verdict == "TRUSTED":
        return "TRUSTED: every event the canary sent was counted, and its A/A test shows no winner."
    reasons = []
    for check in checks or ():
        if check.get("ok") or not check.get("blocking", True):
            continue
        name, detail = check.get("check"), check.get("detail") or {}
        if name in ("exposure_reconciliation", "conversion_reconciliation"):
            what = "exposures" if name.startswith("exposure") else "conversions"
            for row in detail:
                if not row.get("ok"):
                    sent, counted = row.get("sent", 0), row.get("counted", 0)
                    change = f" ({(counted - sent) / sent:+.0%})" if sent else ""
                    reasons.append(f"{row.get('arm')} {what}: {sent} sent, {counted} counted{change}")
        elif name == "sample_ratio":
            counted = detail.get("counted") or {}
            split = "/".join(str(counted[a]) for a in sorted(counted))
            p = detail.get("p_value")
            reasons.append(f"split {split} doesn't match the declared split"
                           + (f" (p = {p:.2g})" if isinstance(p, (int, float)) else ""))
        elif name == "aa_no_winner":
            chances = {a: c for a, c in (detail.get("chance_to_win") or {}).items() if c is not None}
            shown = ", ".join(f"{a} {c:.1%}" for a, c in sorted(chances.items()))
            reasons.append(f"identical arms produced a confident winner ({shown})")
        elif name == "results_available":
            reasons.append("Flagsmith returned no results for the canary's experiment")
        else:
            reasons.append(f"{name} failed")
    if error:
        reasons.append(f"the canary window could not finish ({error})")
    return f"{verdict}: " + ("; ".join(reasons) or "no detail") + ". " + RED_ADVICE


def publish(admin, settings, verdict, window_id, summary, message=None):
    feature = find_feature(admin, settings.project_id, settings.trust_feature)
    if feature is None:
        raise RuntimeError(f"trust flag {settings.trust_feature!r} does not exist; run scripts/bootstrap.py")
    checked_at = now_iso()
    previous = _current_document(admin, settings, feature["id"])
    # Remember the last time the pipeline was not trusted, so an experiment that collected data
    # during that time can be refused even after the canary turns green again.
    last_untrusted = checked_at if verdict != "TRUSTED" else previous.get("last_untrusted_at")
    document = {"verdict": verdict, "message": message or describe(verdict), "window": window_id,
                "checked_at": checked_at, "summary": summary, "last_untrusted_at": last_untrusted}
    set_feature_state(admin, settings.environment_key, feature["id"], verdict == "TRUSTED",
                      json.dumps(document, separators=(",", ":")))
    return document


def read(settings, sdk=None):
    """Read the trust flag the way a deploy script would. Returns (trusted, reason, document)."""
    try:
        sdk = sdk or Flagsmith(environment_key=settings.environment_key, api_url=settings.api + "/")
        flag = sdk.get_environment_flags().get_flag(settings.trust_feature)
    except Exception as error:  # any failure to read is a closed gate
        return False, f"cannot read trust flag: {error.__class__.__name__}", None
    if getattr(flag, "is_default", False):
        return False, "trust flag missing", None
    try:
        document = json.loads(flag.value) if flag.value else {}
    except (TypeError, ValueError):
        return False, "trust flag value is not readable", None
    checked_at = document.get("checked_at")
    if not checked_at:
        return False, "no canary verdict yet", document
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(checked_at)).total_seconds() / 60
    max_age = settings.thresholds["verdict_max_age_minutes"]
    if age > max_age:
        return False, f"canary verdict is stale ({age:.0f} min old, limit {max_age})", document
    if not flag.enabled or document.get("verdict") != "TRUSTED":
        failed = (document.get("summary") or {}).get("failed") or []
        return False, f"canary verdict {document.get('verdict')}" + (f": {', '.join(failed)}" if failed else ""), document
    return True, f"canary verdict TRUSTED ({age:.0f} min old, window {document.get('window')})", document


def tainted_by_red_canary(experiment_started_at, document):
    """True if the experiment was collecting data at or before the canary's last red verdict."""
    last = (document or {}).get("last_untrusted_at")
    if not last or not experiment_started_at:
        return False
    started = datetime.fromisoformat(str(experiment_started_at).replace("Z", "+00:00"))
    return started <= datetime.fromisoformat(last)
