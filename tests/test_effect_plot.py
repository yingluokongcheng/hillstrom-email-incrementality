"""Synthetic counts test the chart independently of the seven frozen outputs."""
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from plot_effects import render


def example():
    def comparison(name, region=None):
        scale = 3 if region is None else 1
        row = dict(treatment=name, control="No E-Mail", status="ok", outcome="conversion",
                   n_treatment=1000 * scale, events_treatment=12 * scale,
                   n_control=1000 * scale, events_control=10 * scale,
                   ci_low=-0.001, difference=0.002, ci_high=0.005,
                   confidence_level=0.975 if region is None else 0.95)
        if region:
            row["region"] = region
        return row

    arms = ["Mens E-Mail", "Womens E-Mail"]
    return dict(n_retained=9000, benchmark=0.001, primary=[comparison(t) for t in arms],
                exploratory_regions=[comparison(t, r) for t in arms for r in ("Urban", "Suburban", "Rural")])


class EffectPlotTests(unittest.TestCase):
    def test_units_and_crossing_zero_survive_row_reordering(self):
        data = example()
        svg = render(data)
        data["exploratory_regions"].reverse()
        self.assertEqual(svg, render(data))
        text = "".join(ElementTree.fromstring(svg).itertext())
        self.assertEqual(text.count("+0.2000  [-0.1000, +0.5000]"), 8)
        self.assertIn("+0.10 pp scenario", text)

    def test_missing_or_duplicate_region_fails(self):
        data = example()
        rows = data["exploratory_regions"]
        rows.pop()
        with self.assertRaisesRegex(ValueError, "Missing"):
            render(data)
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            render(data)

    def test_mislabelled_confidence_and_bad_bounds_fail(self):
        for field, value in [("confidence_level", 0.95), ("ci_low", 0.004),
                             ("ci_high", float("nan")), ("difference", 0.001)]:
            data = example()
            data["primary"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                render(data)

    def test_consistent_rates_can_hide_wrong_denominators(self):
        data = example()
        row = data["exploratory_regions"][0]
        row.update(n_treatment=2000, events_treatment=24)
        with self.assertRaisesRegex(ValueError, "Regional counts"):
            render(data)
        row.update(n_control=2000, events_control=20)
        with self.assertRaisesRegex(ValueError, "shared control"):
            render(data)
