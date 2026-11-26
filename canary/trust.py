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


def publish(admin, settings, verdict, window_id, summary):
    feature = find_feature(admin, settings.project_id, settings.trust_feature)
    if feature is None:
        raise RuntimeError(f"trust flag {settings.trust_feature!r} does not exist; run scripts/bootstrap.py")
    checked_at = now_iso()
    previous = _current_document(admin, settings, feature["id"])
    # Remember the last time the pipeline was not trusted, so an experiment that collected data
    # during that time can be refused even after the canary turns green again.
    last_untrusted = checked_at if verdict != "TRUSTED" else previous.get("last_untrusted_at")
    document = {"verdict": verdict, "window": window_id, "checked_at": checked_at, "summary": summary,
                "last_untrusted_at": last_untrusted}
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
