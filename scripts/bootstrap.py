"""One-time setup of a local Flagsmith for aa-canary.

Creates an admin user, organisation, master API key, project, a Production
environment with the Postgres warehouse connection, and the trust flag.
Writes connection settings to .env.local (git-ignored). Never prints secrets.

If you already run Flagsmith, skip this and set CANARY_* variables yourself
(see README).
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from canary.flagsmith_api import Admin, find_feature  # noqa: E402

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8100"
LOCAL = ROOT / ".env.local"
TRUST_FEATURE = "canary_pipeline_trusted"


def wait_for_api():
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{URL}/health", timeout=5):
                return
        except (urllib.error.URLError, OSError):
            time.sleep(2)
    sys.exit(f"Flagsmith is not answering at {URL}")


def main():
    if LOCAL.exists():
        sys.exit(f"{LOCAL.name} already exists; delete it to bootstrap again")
    wait_for_api()
    public = Admin(f"{URL}/api/v1")
    password = secrets.token_urlsafe(24) + "aA1!"
    signup = public.post("/auth/users/", {
        "email": "canary-admin@example.invalid", "password": password, "re_password": password,
        "first_name": "Canary", "last_name": "Admin",
    })
    user = Admin(f"{URL}/api/v1", token=signup["key"])
    org = user.post("/organisations/", {"name": "aa-canary"})
    key = user.post(f"/organisations/{org['id']}/master-api-keys/", {"name": "aa-canary", "is_admin": True})["key"]
    admin = Admin(f"{URL}/api/v1", api_key=key)

    project = admin.post("/projects/", {"name": "Demo Shop", "organisation": org["id"]})
    env = admin.post("/environments/", {"name": "Production", "project": project["id"]})
    warehouse = admin.post(f"/environments/{env['api_key']}/warehouse-connections/", {
        "warehouse_type": "postgres", "config": {"source": "flagsmith_database"},
    })
    if not find_feature(admin, project["id"], TRUST_FEATURE):
        admin.post(f"/projects/{project['id']}/features/", {
            "name": TRUST_FEATURE, "default_enabled": False, "initial_value": json.dumps({"verdict": "NO_DATA"}),
            "description": "Written by aa-canary. Enabled only while the experiment pipeline passes its A/A checks. "
                           "Rollout scripts must refuse to ship when this is off, missing or stale.",
        })

    LOCAL.write_text("\n".join([
        f"CANARY_FLAGSMITH_URL={URL}",
        f"CANARY_ADMIN_KEY={key}",
        f"CANARY_PROJECT_ID={project['id']}",
        f"CANARY_ENVIRONMENT_KEY={env['api_key']}",
        f"CANARY_TRUST_FEATURE={TRUST_FEATURE}",
        "CANARY_DASHBOARD_EMAIL=canary-admin@example.invalid",
        f"CANARY_DASHBOARD_PASSWORD={password}",
        "",
    ]), encoding="utf-8")
    print(f"organisation {org['id']}, project {project['id']} (Demo Shop), environment Production, "
          f"warehouse {warehouse.get('warehouse_type')}/{warehouse.get('status')}")
    print(f"wrote {LOCAL.name}. Dashboard: {URL} (login details are in {LOCAL.name})")


if __name__ == "__main__":
    main()
