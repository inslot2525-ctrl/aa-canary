"""The trust flag: the canary's verdict, stored in Flagsmith itself.

The canary writes its latest verdict to a boolean flag (enabled = trusted) whose
value is a small JSON document. Anything that ships experiment winners reads the
flag through the normal Flagsmith SDK and must refuse when it is off, missing,
unreadable or stale. Every failure mode closes the gate.
"""
import json
from datetime import datetime, timezone

from flagsmith import Flagsmith

from .flagsmith_api import find_feature, set_feature_state


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def publish(admin, settings, verdict, window_id, summary):
    feature = find_feature(admin, settings.project_id, settings.trust_feature)
    if feature is None:
        raise RuntimeError(f"trust flag {settings.trust_feature!r} does not exist; run scripts/bootstrap.py")
    document = {"verdict": verdict, "window": window_id, "checked_at": now_iso(), "summary": summary}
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
