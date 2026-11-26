"""Generate docs/fake-win.svg from the conversion_loss Demo Shop run in results/demo/.
Every number in the figure is read from that file.   python scripts/make_figures.py"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def srm_p(a, b):
    n = a + b
    chi = (a - n / 2) ** 2 / (n / 2) * 2
    return math.erfc(math.sqrt(chi / 2))


def main():
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "results" / "demo").glob("*.json"))]
    run = next(r for r in reversed(runs) if r["fault"] == "conversion_loss")
    chance = run["flagsmith_inference"]["treatment"]["chance_to_win"]
    sent_c, sent_t = run["sent"]["conversions"]["control"], run["sent"]["conversions"]["treatment"]
    got_c, got_t = run["counted"]["conversions"]["control"], run["counted"]["conversions"]["treatment"]
    exp_c, exp_t = run["counted"]["exposures"]["control"], run["counted"]["exposures"]["treatment"]
    p = srm_p(exp_c, exp_t)

    width, left, bar_w, scale = 760, 150, 22, 420 / max(sent_c, sent_t, got_c, got_t)
    rows = []
    y = 150
    for label, sent, got in (("Control", sent_c, got_c), ("Treatment", sent_t, got_t)):
        lost = sent - got
        rows.append(f'''
  <text x="{left - 16}" y="{y + 18}" text-anchor="end" class="label">{label}</text>
  <rect x="{left}" y="{y}" width="{sent * scale:.1f}" height="{bar_w}" rx="3" class="sent"/>
  <text x="{left + sent * scale + 8:.1f}" y="{y + 16}" class="num">{sent} sent by the app</text>
  <rect x="{left}" y="{y + bar_w + 6}" width="{got * scale:.1f}" height="{bar_w}" rx="3" class="{'lost' if lost else 'ok'}"/>
  <text x="{left + got * scale + 8:.1f}" y="{y + bar_w + 22}" class="num{' bad' if lost else ''}">{got} counted by Flagsmith{f"  ({lost} lost)" if lost else ""}</text>''')
        y += 2 * bar_w + 34
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 340" width="{width}" role="img"
     aria-label="Flagsmith reports a {chance:.1%} chance the new button wins; {sent_c - got_c} of {sent_c} control conversions were lost">
  <style>
    .card {{ fill: #ffffff; stroke: #d0d7de; }}
    text {{ font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; fill: #1f2328; }}
    .h1 {{ font-size: 22px; font-weight: 700; }}
    .h2 {{ font-size: 15px; fill: #57606a; }}
    .label {{ font-size: 14px; font-weight: 600; }}
    .num {{ font-size: 13px; fill: #57606a; }}
    .bad {{ fill: #cf222e; font-weight: 600; }}
    .sent {{ fill: #8c959f; }}
    .ok {{ fill: #1a7f37; }}
    .lost {{ fill: #cf222e; }}
    .foot {{ font-size: 13px; fill: #57606a; }}
  </style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="339" rx="10" class="card"/>
  <text x="28" y="48" class="h1">Flagsmith: {chance:.1%} chance the new button wins.</text>
  <text x="28" y="76" class="h2">Both arms convert at the same true rate (10%). The button does nothing.</text>
  <text x="28" y="118" class="label">Conversion events</text>
  {''.join(rows)}
  <text x="28" y="318" class="foot">Split {exp_c} / {exp_t} (sample-ratio p = {p:.2f}, looks healthy) · plenty of conversions in both arms · only sent-vs-counted catches it</text>
</svg>
'''
    out = ROOT / "docs" / "fake-win.svg"
    out.write_text(svg, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
