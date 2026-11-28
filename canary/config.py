"""Settings and thresholds.

Connection settings come from environment variables or `.env.local` (written by
`scripts/bootstrap.py`). Thresholds are frozen in `experiment/thresholds.json`
before any holdout window runs; the defaults below are only used if that file
is missing.
"""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
# Running from a clone uses the repo folder; an installed copy (pip install) uses the working directory.
ROOT = _REPO if (_REPO / "compose.yaml").exists() else Path.cwd()
LOCAL_ENV = ROOT / ".env.local"
THRESHOLDS_FILE = ROOT / "experiment" / "thresholds.json"
RESULTS = ROOT / "results"

DEFAULT_THRESHOLDS = {
    # Sample-ratio mismatch: alarm when the chi-square p-value is below this.
    "srm_alpha": 0.001,
    # Sent-versus-counted reconciliation, per arm. Counted may fall short of sent
    # by at most this fraction, and may never exceed sent by more than over_tolerance.
    "exposure_loss_tolerance": 0.02,
    "conversion_loss_tolerance": 0.02,
    "over_tolerance": 0.0,
    # A/A check: an A/A test has no real difference, so a confident "winner" means bias.
    "aa_chance_to_win_low": 0.01,
    "aa_chance_to_win_high": 0.99,
    # A trust verdict older than this is treated as missing (fail closed).
    "verdict_max_age_minutes": 90,
    # If true, a window that fails only statistical checks (sample_ratio, aa_no_winner) is
    # confirmed with one more window before the canary turns red.
    "confirm_statistical_failures": False,
    # From docs.flagsmith.com/experimentation/statistics: the sample-ratio warning runs from 100 identities;
    # "winning" is >95% chance to win; results show once every arm has 50 identities and 5 conversions.
    # Requiring the credible interval to clear zero is our own stricter addition (ship.decision_problems).
    "srm_min_identities": 100,
    "winner_chance_to_win": 0.95,
    "min_identities_per_arm": 50,
    "min_conversions_per_arm": 5,
}


def _read_env_file(path):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


@dataclass
class Settings:
    url: str
    admin_key: str
    project_id: int
    environment_key: str
    trust_feature: str = "canary_pipeline_trusted"
    thresholds: dict = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))

    @property
    def api(self):
        return self.url.rstrip("/") + "/api/v1"

    @property
    def events_url(self):
        return self.url.rstrip("/") + "/api/"


def load_thresholds():
    thresholds = dict(DEFAULT_THRESHOLDS)
    if THRESHOLDS_FILE.exists():
        thresholds.update(json.loads(THRESHOLDS_FILE.read_text(encoding="utf-8")))
    return thresholds


def load_settings(read_only=False):
    """read_only=True needs only the URL and environment key: enough to read the trust flag,
    so a deploy pipeline never has to hold an admin key."""
    values = _read_env_file(LOCAL_ENV)
    values.update({k: v for k, v in os.environ.items() if k.startswith("CANARY_")})
    required = ("CANARY_FLAGSMITH_URL", "CANARY_ENVIRONMENT_KEY") if read_only else (
        "CANARY_FLAGSMITH_URL", "CANARY_ADMIN_KEY", "CANARY_PROJECT_ID", "CANARY_ENVIRONMENT_KEY")
    missing = [k for k in required if not values.get(k)]
    if missing:
        raise SystemExit(f"missing settings: {', '.join(missing)}. Run scripts/bootstrap.py "
                         f"or set them as environment variables.")
    return Settings(
        url=values["CANARY_FLAGSMITH_URL"],
        admin_key=values.get("CANARY_ADMIN_KEY", ""),
        project_id=int(values.get("CANARY_PROJECT_ID") or 0),
        environment_key=values["CANARY_ENVIRONMENT_KEY"],
        trust_feature=values.get("CANARY_TRUST_FEATURE", "canary_pipeline_trusted"),
        thresholds=_thresholds_with_env(values),
    )


def _thresholds_with_env(values):
    thresholds = load_thresholds()
    if values.get("CANARY_MAX_AGE_MINUTES"):
        thresholds["verdict_max_age_minutes"] = float(values["CANARY_MAX_AGE_MINUTES"])
    return thresholds
