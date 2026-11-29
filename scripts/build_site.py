"""Build site/index.html from results/. No backend, no keys; every number comes
from a file in results/.   python scripts/build_site.py"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "site" / "index.html"


def esc(value):
    return html.escape(str(value))


def fmt_p(p):
    if p is None:
        return '<span class="null">null</span>'
    return f"{p:.2e}" if p < 0.001 else f"{p:.3f}"


def counts(d):
    return " / ".join(f"{k} {v}" for k, v in sorted((d or {}).items()))


def matrix_section(name, summary):
    rows = []
    for r in summary["rows"]:
        cls = "ok" if r["verdict"] == "TRUSTED" else "bad"
        chance = r.get("chance_to_win")
        rows.append(
            f"<tr><td>{esc(r['fault'])}</td><td class='num'>{esc(counts(r['sent']))}</td>"
            f"<td class='num'>{esc(counts(r['counted']))}</td><td class='num'>{fmt_p(r['own_srm_p'])}</td>"
            f"<td class='num'>{fmt_p(r['flagsmith_srm_p'])}</td>"
            f"<td class='num'>{'-' if chance is None else f'{chance:.3f}'}</td>"
            f"<td><span class='pill {cls}'>{esc(r['verdict'])}</span></td>"
            f"<td>{esc(', '.join(r['failed']) or '-')}</td></tr>")
    return f"""
<section>
  <h2>{esc(name)}</h2>
  <p class="lede">{f"Faulty windows flagged: <b>{summary['detected']}/{summary['faulty_windows']}</b>. " if summary['faulty_windows'] else ""}
  Clean windows flagged (false alarms): <b>{summary['false_alarms']}/{summary['clean_windows']}</b>.</p>
  <div class="scroll"><table>
    <thead><tr><th>Fault</th><th>Sent exposures</th><th>Counted by Flagsmith</th><th>Our SRM p</th>
    <th>Flagsmith SRM p</th><th>Chance to win (A/A)</th><th>Verdict</th><th>Failed checks</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table></div>
</section>"""


def demo_section(demos):
    if not demos:
        return ""
    cards = []
    for d in demos:
        chance = (d.get("flagsmith_inference", {}).get("treatment") or {}).get("chance_to_win")
        cards.append(f"""
  <div class="card">
    <h3>{'Broken pipeline' if d['fault'] != 'none' else 'Clean pipeline'} <small>({esc(d['fault'])})</small></h3>
    <p>True conversion rates: {esc(counts(d['true_rates']))}. The button does nothing.</p>
    <p>Sent: {esc(counts(d['sent']['exposures']))}. Counted: {esc(counts(d['counted']['exposures']))}.</p>
    <p class="big">{'-' if chance is None else f'{chance:.1%}'}</p>
    <p>Flagsmith's chance that treatment wins. Flagsmith SRM p: {fmt_p(d.get('flagsmith_srm_p_value'))}</p>
  </div>""")
    return f"""
<section>
  <h2>Demo Shop: a fake win</h2>
  <p class="lede">A product experiment with no real effect, run once through a pipeline that loses some
  treatment exposures and once through a clean one.</p>
  <div class="cards">{''.join(cards)}</div>
</section>"""


def main():
    sections = []
    demos = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((RESULTS / "demo").glob("*.json"))]
    sections.append(demo_section(demos))
    order = {"holdout-random": 0, "holdout": 0, "dev-sweep-1": 1, "dev-clean-20": 2}
    folders = [p for p in RESULTS.iterdir() if p.is_dir() and (p / "summary.json").exists()]
    for folder in sorted(folders, key=lambda p: (order.get(p.name, 9), p.name)):
        title = {"holdout-random": "Randomized blind holdout (schedule drawn from drand after the code was locked)",
                 "holdout": "Holdout (sealed faults, thresholds locked before the run)",
         "dev-sweep-1": "Dev fault sweep", "dev-clean-20": "Dev clean windows (false-alarm check)"}.get(
            folder.name, f"Dev run: {folder.name}")
        sections.append(matrix_section(title, json.loads((folder / "summary.json").read_text(encoding="utf-8"))))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>aa-canary results</title>
<style>
:root{{--bg:#fbfaf7;--fg:#1d1d1b;--muted:#6b6a65;--line:#e3e0d8;--ok:#1f7a4d;--bad:#b3261e;--card:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151513;--fg:#ecebe6;--muted:#a3a29c;--line:#33322e;--ok:#5cc28d;--bad:#ff8a80;--card:#1d1d1a}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1040px;margin:0 auto;padding:32px 16px 64px}}
h1{{font-size:28px;margin:0 0 8px}} h2{{font-size:20px;margin:40px 0 8px}} h3{{margin:0 0 8px;font-size:16px}}
.lede{{color:var(--muted);margin:0 0 16px}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--muted);font-weight:600}} .num{{font-variant-numeric:tabular-nums;white-space:nowrap}}
.pill{{font-weight:700;font-size:12px;padding:2px 8px;border-radius:999px;border:1px solid currentColor}}
.ok{{color:var(--ok)}} .bad{{color:var(--bad)}} .null{{color:var(--bad);font-weight:600}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
.card p{{margin:4px 0}} .big{{font-size:36px;font-weight:700}}
footer{{margin-top:48px;color:var(--muted);font-size:14px}}
</style></head><body><main>
<h1>aa-canary results</h1>
<p class="lede">Every number on this page is read from <code>results/</code> in the repository. All traffic is
synthetic and labelled. A TRUSTED verdict means no fault was detected in the tested paths.</p>
{''.join(sections)}
<footer>Flagsmith 2.294.0, self-hosted. Sample-ratio check on rollout experiments: see Flagsmith draft PR #8798.</footer>
</main></body></html>"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
