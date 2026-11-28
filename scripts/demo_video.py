"""Run the terminal part of the demo video as one take, with titles and pauses.

  python scripts/demo_video.py                    # creates the fake-win experiment first (about 2 min)
  python scripts/demo_video.py --experiment 40    # reuse an experiment made with demo_shop.py

All traffic is synthetic. Takes about 10 minutes; cut the waiting in editing.
The whole session is also saved to results/video-take/<time>.txt for fact-checking.
"""
import argparse
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
OUT = ROOT / "results" / "video-take"
LOG = []


def title(text):
    bar = "=" * min(78, len(text) + 4)
    block = f"\n{bar}\n  {text}\n{bar}\n"
    print(block, flush=True)
    LOG.append(block)
    time.sleep(2.5)


def run(*args, show=None):
    shown = "$ " + " ".join(show or ["python", *args])
    print(shown, flush=True)
    LOG.append(shown + "\n")
    proc = subprocess.Popen([PY, "-u", *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    lines = []
    for line in proc.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    proc.wait()
    LOG.extend(lines)
    time.sleep(2)
    return "".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", type=int)
    args = parser.parse_args()

    title("Demo Shop tests a new checkout button. The button does nothing.")
    experiment = args.experiment
    if experiment is None:
        output = run("scripts/demo_shop.py", "--fault", "conversion_loss", "--n", "2000", "--seed", "21")
        match = re.search(r"experiment (\d+):", output)
        if not match:
            sys.exit("could not create the demo experiment")
        experiment = int(match.group(1))

    title("Every check on the experiment's own numbers passes, even Flagsmith's rule for a winner")
    run("-m", "canary", "verify", "--experiment", str(experiment), "--winner", "treatment", "--no-gate")

    title("aa-canary: an A/A test through the same pipeline, counting what was sent")
    run("-m", "canary", "window", "--fault", "conversion_loss")
    run("-m", "canary", "status")

    title("Try to ship the winner")
    run("-m", "canary", "ship", "--experiment", str(experiment), "--winner", "treatment", "--dry-run")

    title("Fix the pipeline. The canary goes green.")
    run("-m", "canary", "window")
    run("-m", "canary", "status")

    title("The old experiment still can't ship: it collected data while the pipeline was broken")
    run("-m", "canary", "ship", "--experiment", str(experiment), "--winner", "treatment", "--dry-run")

    title("Rerun it on the fixed pipeline")
    run("scripts/demo_shop.py", "--n", "2000", "--seed", "22")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + ".txt")
    path.write_text("".join(LOG), encoding="utf-8")
    print(f"\nsaved this take to {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
