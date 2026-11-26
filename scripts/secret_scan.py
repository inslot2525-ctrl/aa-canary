"""Block commits that add likely secrets. Used by .githooks/pre-commit.

Run on staged changes:   python scripts/secret_scan.py --staged
Run on full history:     python scripts/secret_scan.py --history
"""
import re
import subprocess
import sys

PATTERNS = [
    ("Flagsmith server or master key", re.compile(r"\bser\.[A-Za-z0-9]{20,}")),
    ("Flagsmith master API key", re.compile(r"Api-Key\s+[A-Za-z0-9_.\-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9]{32,}")),
    ("GitHub token", re.compile(r"\bgh[opsu]_[A-Za-z0-9]{30,}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    # NAME=value at the start of a line (env files), or NAME = "literal" in code.
    ("assigned secret", re.compile(
        r"^\+\s*(export\s+)?[A-Z0-9_]*(SECRET|PASSWORD|TOKEN|API_KEY|ADMIN_KEY)[A-Z0-9_]*=[A-Za-z0-9_\-+/=.]{16,}"
        r"|(?i:[A-Z0-9_]*(SECRET|PASSWORD|TOKEN|API_KEY|ADMIN_KEY)[A-Z0-9_\"']*\s*[:=]\s*['\"][A-Za-z0-9_\-+/=.]{16,}['\"])")),
]
BLOCKED_FILES = re.compile(r"(^|/)\.env(\.(?!example$)[^/]*)?$")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


def scan(diff_text):
    hits = []
    current = "?"
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for label, pattern in PATTERNS:
            if pattern.search(line):
                hits.append((current, label))
    return hits


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--staged"
    if mode == "--history":
        diff = git("log", "-p", "--all", "--no-color")
        names = git("log", "--all", "--name-only", "--pretty=format:").split()
    else:
        diff = git("diff", "--cached", "--no-color", "--unified=0")
        names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR").split()
    hits = [(n, "secret file") for n in names if BLOCKED_FILES.search(n)]
    hits += scan(diff)
    if hits:
        for name, label in sorted(set(hits)):
            print(f"BLOCKED: {label} in {name}", file=sys.stderr)
        print("Remove the secret (and rotate it if it was real), then commit again.", file=sys.stderr)
        return 1
    print(f"secret scan ({mode[2:]}): clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
