"""Draw docs/sensitivity.svg from results/sensitivity/sensitivity.json (run scripts/sensitivity.py first)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "results" / "sensitivity" / "sensitivity.json").read_text(encoding="utf-8"))
N = 400
PANELS = [("exposure_loss_one_arm", "Exposures lost in one arm"),
          ("exposure_loss_both_arms", "Exposures lost in both arms"),
          ("conversion_loss_one_arm", "Conversions lost in one arm")]
SERIES = [("reconciliation_fires", "Counting what was sent", "recon", ""),
          ("sample_ratio_fires", "Sample-ratio test", "ratio", "6 4")]
W, H = 760, 410
LEFT, TOP, PW, PH, GAP = 62, 140, 196, 170, 34
XMAX = 0.30


def x_at(px, loss):
    return px + loss / XMAX * PW


def y_at(share):
    return TOP + PH - share * PH


def main():
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" role="img"
     aria-label="Share of simulated 400-identity windows flagged, by loss rate: counting what was sent catches small losses that the sample-ratio test misses">
  <style>
    .card {{ fill: #ffffff; stroke: #d0d7de; }}
    text {{ font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; fill: #1f2328; }}
    .h1 {{ font-size: 20px; font-weight: 700; }}
    .h2 {{ font-size: 14px; fill: #57606a; }}
    .ptitle {{ font-size: 13px; font-weight: 600; }}
    .tick {{ font-size: 11px; fill: #57606a; }}
    .grid {{ stroke: #eaeef2; stroke-width: 1; }}
    .axis {{ stroke: #8c959f; stroke-width: 1; }}
    .recon {{ stroke: #257de0; }}
    .ratio {{ stroke: #f47230; }}
    .line {{ fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }}
    .dot-recon {{ fill: #257de0; stroke: #ffffff; stroke-width: 2; }}
    .dot-ratio {{ fill: #f47230; stroke: #ffffff; stroke-width: 2; }}
    .legend {{ font-size: 13px; }}
    .foot {{ font-size: 12px; fill: #57606a; }}
  </style>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" class="card"/>
  <text x="28" y="40" class="h1">At 400 identities, a ratio test misses most loss. Counting doesn't.</text>
  <text x="28" y="64" class="h2">Share of simulated windows each check flags, by how much of the data is lost</text>''']
    lx = 28
    for _, label, cls, dash in SERIES:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'  <line x1="{lx}" y1="88" x2="{lx + 26}" y2="88" class="line {cls}"{dash_attr}/>')
        parts.append(f'  <text x="{lx + 34}" y="92" class="legend">{label}</text>')
        lx += 230
    for index, (key, title) in enumerate(PANELS):
        px = LEFT + index * (PW + GAP)
        rows = [r for r in DATA["scenarios"][key] if r["identities"] == N and r["loss"] <= XMAX]
        parts.append(f'  <text x="{px}" y="{TOP - 12}" class="ptitle">{title}</text>')
        for share in (0, 0.5, 1.0):
            y = y_at(share)
            parts.append(f'  <line x1="{px}" y1="{y:.1f}" x2="{px + PW}" y2="{y:.1f}" class="grid"/>')
            if index == 0:
                parts.append(f'  <text x="{px - 8}" y="{y + 4:.1f}" text-anchor="end" class="tick">{share:.0%}</text>')
        parts.append(f'  <line x1="{px}" y1="{TOP + PH}" x2="{px + PW}" y2="{TOP + PH}" class="axis"/>')
        for loss in (0, 0.10, 0.20, 0.30):
            parts.append(f'  <text x="{x_at(px, loss):.1f}" y="{TOP + PH + 16}" text-anchor="middle" '
                         f'class="tick">{loss:.0%}</text>')
        for field, label, cls, dash in SERIES:
            points = " ".join(f"{x_at(px, r['loss']):.1f},{y_at(r[field]):.1f}" for r in rows)
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            parts.append(f'  <polyline points="{points}" class="line {cls}"{dash_attr}/>')
            for r in rows:
                parts.append(f'  <circle cx="{x_at(px, r["loss"]):.1f}" cy="{y_at(r[field]):.1f}" r="4" '
                             f'class="dot-{cls}"><title>{label}: {r[field]:.1%} of windows flagged at '
                             f'{r["loss"]:.1%} loss</title></circle>')
    parts.append(f'  <text x="{LEFT + PW + GAP / 2 + PW / 2}" y="{TOP + PH + 36}" text-anchor="middle" '
                 f'class="tick">share of exposures or conversions lost</text>')
    parts.append(f'  <text x="28" y="{H - 34}" class="foot">Simulation using aa-canary\'s own check functions and '
                 f'thresholds: {DATA["trials"]} windows per point, 50/50 A/A, conversion rate 0.2.</text>')
    parts.append(f'  <text x="28" y="{H - 16}" class="foot">Data, and the same curves at 2,000 and 10,000 '
                 f'identities: results/sensitivity/sensitivity.json</text>')
    parts.append("</svg>\n")
    path = ROOT / "docs" / "sensitivity.svg"
    path.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
