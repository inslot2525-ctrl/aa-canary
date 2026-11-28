"""Command line: python -m canary <command>

  init     prepare an existing Flagsmith project (trust flag, warehouse check)
  window   run one A/A window, verify it, update the trust flag
  watch    run windows forever (the permanent canary)
  matrix   run a schedule of windows (clean and faulty) and store every record
  verify   check any experiment by id (sample ratio against its own declared split)
  status   show the trust flag as a deploy script sees it
  ship     ship a winner through the gate (refuses when the canary is not green)
  faults   list the injectable faults
  replay   the 99.3% fake-win story from saved results (no Flagsmith needed)
"""
import argparse
import json
import sys
import time

from . import trust
from .config import RESULTS, load_settings
from .faults import FAULTS


def cmd_window(args):
    from .window import run_window
    settings = load_settings()
    record = run_window(
        settings, fault_name=args.fault, n=args.n, seed=args.seed, conversion_rate=args.rate,
        publish=not args.no_publish)
    print(f"verdict: {record['verdict']}" + (f" (failed: {', '.join(record['failed'])})" if record["failed"] else ""))
    return 0 if record["verdict"] == "TRUSTED" else 1


def cmd_watch(args):
    from .flagsmith_api import Admin
    from .window import run_window
    settings = load_settings()
    seed = args.seed
    while True:
        try:
            record = run_window(settings, n=args.n, seed=seed)
            print(f"verdict: {record['verdict']} {record['failed'] or ''}", flush=True)
        except Exception as error:  # keep watching; a window that can't finish is a red result
            print(f"window failed: {error.__class__.__name__}: {str(error)[:200]}", flush=True)
            try:
                trust.publish(Admin(settings.api, api_key=settings.admin_key), settings, "NO_DATA",
                              f"error-{int(time.time())}", {"failed": ["window_error"], "error": str(error)[:200]},
                              message=trust.describe("NO_DATA", error=error.__class__.__name__))
            except Exception:
                pass  # Flagsmith unreachable: the verdict goes stale and the gate closes on its own
        seed += 1
        time.sleep(args.every * 60)


def cmd_init(_args):
    """Prepare an existing Flagsmith project: trust flag present, warehouse connected."""
    from .flagsmith_api import Admin, find_feature
    settings = load_settings()
    admin = Admin(settings.api, api_key=settings.admin_key)
    feature = find_feature(admin, settings.project_id, settings.trust_feature)
    if feature:
        print(f"trust flag {settings.trust_feature!r} exists")
    else:
        admin.post(f"/projects/{settings.project_id}/features/", {
            "name": settings.trust_feature, "default_enabled": False,
            "initial_value": json.dumps({"verdict": "NO_DATA"}),
            "description": "Written by aa-canary. Enabled only while the experiment pipeline passes its A/A checks.",
        })
        print(f"created trust flag {settings.trust_feature!r} (off until the first TRUSTED window)")
    connections = admin.call("GET", f"/environments/{settings.environment_key}/warehouse-connections/",
                             allow=(404, 405)) or []
    if isinstance(connections, list) and connections:
        c = connections[0]
        print(f"warehouse: {c.get('warehouse_type')} ({c.get('status')}), "
              f"{c.get('total_events_received')} events received")
    else:
        print("no warehouse connection: Experimentation needs one. On self-hosted, POST "
              '{"warehouse_type": "postgres", "config": {"source": "flagsmith_database"}} to '
              "/api/v1/environments/<key>/warehouse-connections/")
        return 1
    print("ready: run `python -m canary window`, then `python -m canary watch --every 15`")
    return 0


def cmd_matrix(args):
    from .window import run_window
    settings = load_settings()
    import hashlib
    raw = open(args.schedule, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    if args.sealed:
        expected = open(args.sealed, encoding="utf-8").read().split()[0].lstrip("\\").lower()
        if sha != expected:
            print(f"REFUSED: schedule does not match the sealed hash in {args.sealed}", file=sys.stderr)
            return 2
        print("schedule matches the sealed hash", flush=True)
    schedule = json.loads(raw.decode("utf-8"))
    out = RESULTS / args.name
    out.mkdir(parents=True, exist_ok=True)
    run_info = out / "run.json"
    if not run_info.exists():
        import subprocess
        try:
            commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        except OSError:
            commit = None
        run_info.write_text(json.dumps({"schedule_sha256": sha, "sealed": bool(args.sealed), "code_commit": commit,
                                        "thresholds": settings.thresholds}, indent=2), encoding="utf-8")
    done = {json.loads(p.read_text())["slot"] for p in out.glob("w*.json") if "slot" in json.loads(p.read_text())}
    for slot, entry in enumerate(schedule["windows"]):
        if slot in done:
            continue
        print(f"--- slot {slot + 1}/{len(schedule['windows'])}", flush=True)
        record = run_window(settings, fault_name=entry["fault"], n=entry.get("n", schedule.get("n", 400)),
                            seed=entry["seed"], publish=False, out_dir=out)
        record["slot"] = slot
        (out / f"{record['window']}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        if not args.show:
            print("    stored (verdict hidden until analysis)", flush=True)
        else:
            print(f"    verdict {record['verdict']}", flush=True)
    return 0


def cmd_verify(args):
    from .ship import gate
    settings = load_settings()
    allowed, reasons, details = gate(settings, args.experiment, log=(lambda *_: None), winner=args.winner)
    if args.json:
        print(json.dumps({"allowed": allowed, "reasons": reasons, "experiment_checks": details["own"]["checks"]},
                         indent=2, default=str))
        return 0 if allowed else 2
    own = details["own"]
    by_name = {c["check"]: c for c in own["checks"]}
    sample = by_name["sample_ratio"]["detail"]
    data = by_name["results_available"]["detail"]
    print(f"Experiment {args.experiment}: {details['experiment'].get('name')}")
    chances = {arm: v.get("chance_to_win") for arm, v in (details.get("inference") or {}).items() if isinstance(v, dict)}
    if chances:
        print("  Flagsmith says: " + ", ".join(f"{arm} {c:.1%} chance to win" for arm, c in chances.items() if c is not None)
              + f"; conversions counted {details.get('conversions')}")
    print(f"  {'PASS' if by_name['results_available']['ok'] else 'FAIL'}  results computed "
          f"({data['identities_counted']} identities, as of {data['as_of']})")
    p_value = sample["p_value"]
    print(f"  {'PASS' if by_name['sample_ratio']['ok'] else 'FAIL'}  split {sample['counted']} vs declared "
          f"{sample['declared_split']}: p = {'n/a' if p_value is None else f'{p_value:.3g}'} "
          f"(Flagsmith's own value: {sample['flagsmith_srm_p_value']})")
    print("  Experiment checks: " + ("all pass" if own["verdict"] == "TRUSTED" else "FAILED: " + ", ".join(own["failed"])))
    if args.winner and args.winner != "control":
        problems = details.get("decision_problems") or []
        print(f"  Winner rule for {args.winner!r} (Flagsmith's >95% and 50/5 floor, plus interval clear of zero): "
              + ("met" if not problems
                 else "NOT met: " + "; ".join(problems)))
    if args.no_gate:
        return 0 if own["verdict"] == "TRUSTED" else 2
    print("Gate: " + ("ALLOWED" if allowed else "BLOCKED: " + "; ".join(reasons)))
    return 0 if allowed else 2


def cmd_status(_args):
    trusted, why, document = trust.read(load_settings(read_only=True))
    print(("GREEN  " if trusted else "RED    ") + why)
    if not trusted and document and document.get("verdict") != "TRUSTED" and document.get("message"):
        print("       " + document["message"])
    return 0 if trusted else 2


def cmd_ship(args):
    from .ship import ship
    return ship(load_settings(), args.experiment, args.winner, dry_run=args.dry_run)


def cmd_replay(_args):
    from .replay import replay
    return replay()


def cmd_faults(_args):
    for fault in FAULTS.values():
        print(f"{fault.name:18} {fault.description}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="canary", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("window")
    p.add_argument("--fault", default="none", choices=sorted(FAULTS))
    p.add_argument("--n", type=int, default=400)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--rate", type=float, default=0.2)
    p.add_argument("--no-publish", action="store_true")
    p.set_defaults(func=cmd_window)
    p = sub.add_parser("watch")
    p.add_argument("--every", type=float, default=15, help="minutes between windows")
    p.add_argument("--n", type=int, default=400)
    p.add_argument("--seed", type=int, default=1000)
    p.set_defaults(func=cmd_watch)
    p = sub.add_parser("matrix")
    p.add_argument("schedule")
    p.add_argument("--name", required=True, help="results/<name>/")
    p.add_argument("--show", action="store_true", help="print verdicts as they happen")
    p.add_argument("--sealed", help="hash file the schedule must match, e.g. experiment/holdout.sha256")
    p.set_defaults(func=cmd_matrix)
    p = sub.add_parser("verify")
    p.add_argument("--experiment", type=int, required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--winner", help="also check Flagsmith's rule for calling this variant the winner")
    p.add_argument("--no-gate", action="store_true", help="show only the experiment's own checks")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("status")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("ship")
    p.add_argument("--experiment", type=int, required=True)
    p.add_argument("--winner", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_ship)
    p = sub.add_parser("faults")
    p.set_defaults(func=cmd_faults)
    p = sub.add_parser("replay", help="the fake-win story from saved results, no Flagsmith needed")
    p.set_defaults(func=cmd_replay)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
