"""Build a standalone interval plot from the saved Hillstrom conversion estimates."""
import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/effects.svg"
TREATMENTS = {"Mens E-Mail": "Men’s", "Womens E-Mail": "Women’s"}
REGIONS = ("Urban", "Suburban", "Rural")
INK, MUTED, PRIMARY, REGION = "#142D40", "#486074", "#116A70", "#3456A0"


def intervals(rows, overall):
    """Validate the complete comparison family before putting it on one axis."""
    keys = [(t, area) for t in TREATMENTS for area in (("Overall",) if overall else REGIONS)]
    by_key = {}
    for r in rows:
        key = r["treatment"], r.get("region", "Overall")
        if key not in keys or key in by_key:
            raise ValueError(f"Unexpected or duplicate comparison {key}")
        if (r["status"], r["outcome"], r["control"]) != ("ok", "conversion", "No E-Mail"):
            raise ValueError(f"Invalid comparison {key}")
        if r["confidence_level"] != (0.975 if overall else 0.95):
            raise ValueError(f"Wrong confidence level for {key}")
        values = tuple(100 * r[k] for k in ("ci_low", "difference", "ci_high"))
        low, effect, high = values
        if not -0.2 <= low <= effect <= high <= 1.1:
            raise ValueError(f"Invalid interval or point outside chart scale for {key}")
        for arm in ("treatment", "control"):
            if not 0 <= r["events_" + arm] <= r["n_" + arm] or r["n_" + arm] <= 0:
                raise ValueError(f"Invalid counts for {key}")
        diff = r["events_treatment"] / r["n_treatment"] - r["events_control"] / r["n_control"]
        if not math.isclose(effect, 100 * diff, abs_tol=1e-10):
            raise ValueError(f"Effect disagrees with counts for {key}")
        by_key[key] = values
    if set(by_key) != set(keys):
        raise ValueError("Missing comparisons")
    return [(key, by_key[key]) for key in keys]


def reconcile(result):
    """Count each control group once and reconcile all regional denominators."""
    groups = {}
    for row in result["primary"] + result["exploratory_regions"]:
        for arm in ("control", "treatment"):
            key = row[arm], row.get("region", "Overall")
            counts = row["events_" + arm], row["n_" + arm]
            if groups.setdefault(key, counts) != counts:
                raise ValueError("Comparisons disagree on the shared control")
    arms = (*TREATMENTS, "No E-Mail")
    for arm in arms:
        combined = tuple(sum(groups[arm, area][i] for area in REGIONS) for i in (0, 1))
        if combined != groups[arm, "Overall"]:
            raise ValueError(f"Regional counts do not reconcile for {arm}")
    if sum(groups[arm, "Overall"][1] for arm in arms) != result["n_retained"]:
        raise ValueError("Assigned counts do not reconcile")


def render(result):
    primary = intervals(result["primary"], True)
    regions = intervals(result["exploratory_regions"], False)
    reconcile(result)
    if result["benchmark"] != 0.001:
        raise ValueError("Expected the original +0.10 pp scenario")
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="620" viewBox="0 0 960 620" '
        'role="img" aria-labelledby="title desc" font-family="Arial, Helvetica, sans-serif">',
        '<title id="title">Two-week purchase rate differences versus no email</title>',
        '<desc id="desc">Dots show absolute differences in percentage points. Horizontal bars show '
        'Bonferroni-adjusted 97.5% intervals overall and nominal 95% intervals by region. '
        'The dashed line marks the overall scenario threshold. Both campaigns appear in all three regions.</desc>',
        '<rect width="960" height="620" fill="white"/>',
    ]

    def label(x, y, text, size=15, color=MUTED, bold=False, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                     f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{text}</text>')

    def x(pp):
        return round(238 + (pp + 0.2) * 310, 3)

    label(30, 32, "HILLSTROM  /  EMAIL EXPERIMENT", 14, PRIMARY, True)
    label(930, 32, f'{result["n_retained"]:,} assigned rows', anchor="end")
    label(30, 70, "Two-week purchase rate differences vs. no email", 28, INK, True)
    label(30, 100, "Each row compares one merchandise email with its no-email control. Values are in percentage points.")
    parts.append('<path d="M30 120 H930" stroke="#CFDBE3"/>')
    label(30, 149, "Overall", 19, PRIMARY, True)
    label(117, 149, "97.5% intervals, Bonferroni adjusted")
    label(930, 149, "Estimate  [interval]", bold=True, anchor="end")
    label(30, 306, "By region", 19, REGION, True)
    label(140, 306, "Exploratory  ·  95% intervals without multiplicity adjustment")
    for tick in range(-2, 11, 2):
        at = x(tick / 10)
        color = "#62778A" if tick == 0 else "#DFE6ED"
        parts.append(f'<path d="M{at} 183 V261 M{at} 322 V535" stroke="{color}" stroke-width="1.4"/>')
        label(at, 558, f"{tick / 10:g}", 14, INK, anchor="middle")
    mark = x(result["benchmark"] * 100)
    parts.append(f'<path d="M{mark} 183 V261" stroke="#A24C00" stroke-width="2" stroke-dasharray="5 4"/>')
    label(mark, 176, "+0.10 pp scenario", 14, "#934200", True, "middle")
    for rows, first, step, color in ((primary, 201, 40, PRIMARY), (regions, 339, 36, REGION)):
        for i, ((treatment, region), (low, effect, high)) in enumerate(rows):
            y = first + step * i
            name = TREATMENTS[treatment] + (" merchandise" if region == "Overall" else f"  /  {region}")
            label(30, y + 5, name, 16, INK)
            a, b = x(low), x(high)
            parts.append(f'<path d="M{a} {y} H{b} M{a} {y-6} v12 M{b} {y-6} v12" '
                         f'stroke="{color}" stroke-width="2.6"/>')
            parts.append(f'<circle cx="{x(effect)}" cy="{y}" r="6" stroke="white" fill="{color}"/>')
            label(930, y + 5, f"{effect:+.4f}  [{low:+.4f}, {high:+.4f}]", 16, INK, False, "end")
    parts.append('<path d="M30 578 H930" stroke="#CFDBE3"/>')
    label(30, 603, "Zero means equal purchase rates. Regional estimates cannot establish differences between regions.", 15)
    return "\n".join(parts + ["</svg>", ""]).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the bundled SVG without writing")
    args = parser.parse_args()
    try:
        result = json.loads((ROOT / "reports/effects_results.json").read_text(encoding="utf-8"))
        if hashlib.sha256((ROOT / "config/execution.json").read_bytes()).hexdigest() != result["execution_sha256"]:
            raise ValueError("Execution settings do not match the saved report")
        svg = render(result)
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_bytes() != svg:
                parser.error("Missing or stale docs/effects.svg. Run python scripts/plot_effects.py")
        else:
            OUTPUT.write_bytes(svg)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
