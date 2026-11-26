"""Create .env.stack with random secrets for the local Flagsmith stack. Never prints them."""
import secrets
import sys
from pathlib import Path

target = Path(__file__).resolve().parent.parent / ".env.stack"
if target.exists():
    sys.exit(f"{target.name} already exists; delete it first if you really want new secrets")
target.write_text(
    "".join(f"{name}={secrets.token_urlsafe(32)}\n"
            for name in ("POSTGRES_PASSWORD", "DJANGO_SECRET_KEY", "WAREHOUSE_CREDENTIALS_SECRET")),
    encoding="utf-8")
print(f"wrote {target.name}")
