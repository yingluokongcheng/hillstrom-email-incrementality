"""Exercise the static export before a reproduction run has produced any effects reports."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_preview as preview


def as_csv(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0])
    writer.writeheader()
    for row in rows:
        writer.writerow({k: format(v, ".15g") if isinstance(v, float) else v for k, v in row.items()})
    return stream.getvalue().encode()


def fixture():
    """Synthetic outcomes with the historical arm sizes required for the planning lookup."""
    sizes = {"Mens E-Mail": 21307, "Womens E-Mail": 21387, "No E-Mail": 21306}

    def binary(name, region=None):
        def n(arm):
            size = sizes[arm]
            return size if not region else (size - 14000 if region == "Rural" else 7000)

        base = n("No E-Mail")
        k = 1 if region else 3
        rate, control = 71 * k / n(name), 60 * k / base
        row = dict(treatment=name, control="No E-Mail", outcome="conversion", status="ok",
                   n_treatment=n(name), n_control=base, events_treatment=71 * k, events_control=60 * k,
                   rate_treatment=rate, rate_control=control, difference=rate - control,
                   ci_low=-0.001, ci_high=0.004, confidence_level=0.95)
        if region:
            row["region"] = region
        return row

    tables = {key: [] for key in preview.TABLES}
    for arm in ("Mens E-Mail", "Womens E-Mail"):
        row = binary(arm)
        tables["primary"].append(dict(row, confidence_level=0.975, p_raw=0.2, p_bonferroni=0.4,
                                      z=1.28, significant_bonferroni=False,
                                      delta_per_10000=row["difference"] * 10000, interpretation="omit"))
        tables["exploratory_regions"].extend(binary(arm, r) for r in ("Urban", "Suburban", "Rural"))
        tables["exploratory_visit"].append(dict(row, outcome="visit"))
        tables["exploratory_spend"].append(dict(
            treatment=arm, control="No E-Mail", n_treatment=sizes[arm], n_control=sizes["No E-Mail"],
            mean_treatment=1.25, mean_control=1.0, difference=0.25, ci_low=-0.1, ci_high=0.3,
            confidence_level=0.95, resamples=20000, method="omit"))
    # The historical audit, planning grids and config are copied into isolated test runs.
    source = {k: (ROOT / k).read_bytes() for k in preview.INPUTS if not k.startswith("reports/")}
    audit = json.loads(source[preview.AUDIT + "audit_results.json"])
    report = dict(tables, n_retained=64000, rows_dropped=0, benchmark=0.001,
                  identical_rows_retained=audit["identical_rows_all_members"],
                  data_sha256=audit["raw_sha256"], environment="omit",
                  execution_sha256=hashlib.sha256(source["config/execution.json"]).hexdigest())
    source[preview.EFFECTS] = json.dumps(report).encode()
    for name, path in preview.TABLES.items():
        source[path] = as_csv(tables[name])
    return source


class PreviewDataTests(unittest.TestCase):
    def test_payload_is_aggregate_only_with_unrounded_effects(self):
        source = fixture()
        data = preview.encode(preview.payload(source))
        self.assertEqual(data, preview.encode(preview.payload(source)))
        self.assertTrue(data.startswith(b"globalThis.HILLSTROM = ") and data.endswith(b";\n"))
        self.assertNotIn(b"omit", data)
        result = json.loads(data.split(b" = ", 1)[1][:-2])
        self.assertEqual(set(result), {"n_retained", "rows_dropped", "audit", "benchmark",
                                      *preview.TABLES, *preview.SCENARIOS})
        self.assertEqual([len(result[k]) for k in preview.TABLES], [2, 6, 2, 2])
        original = json.loads(source[preview.EFFECTS])
        self.assertEqual(result["primary"][0]["difference"], original["primary"][0]["difference"])
        self.assertEqual(result["exploratory_regions"][-1]["region"], "Rural")
        self.assertLess(result["exploratory_regions"][-1]["ci_low"], 0)
        self.assertEqual(result["benchmark"], 0.001)
        self.assertNotIn("raw_sha256", result["audit"])

    def test_all_original_planning_choices_keep_their_units(self):
        result = preview.payload(fixture())
        self.assertEqual([len(result[k]) for k in preview.SCENARIOS], [18, 12, 18])
        for row in result["power"] + result["mde"]:
            self.assertEqual(row["population"], "Overall")
        for name in preview.SCENARIOS:
            for row in result[name]:
                for key, value in row.items():
                    if key not in ("population", "treatment"):
                        self.assertIsInstance(value, (float, int))
        example = next(r for r in result["required"]
                       if (r["baseline_scenario"], r["delta_scenario"], r["target_power"]) == (0.01, 0.001, 0.8))
        self.assertEqual((example["n_per_arm_equal"], example["n_three_arms_equal"]), (197509, 592527))

    def test_incomplete_duplicate_or_invalid_planning_cells_fail(self):
        source = fixture()
        for path in preview.SCENARIOS.values():
            table = source[path].splitlines(keepends=True)
            for invalid in (b"".join(table[:1] + table[2:]), source[path] + table[1]):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    preview.payload(source | {path: invalid})
        for name, old, new in (("required", b"592527", b"600000"), ("power", b"21307", b"1"),
                               ("mde", b"0.00319819767949", b"nan")):
            path = preview.SCENARIOS[name]
            with self.subTest(name=name), self.assertRaises(ValueError):
                preview.payload(source | {path: source[path].replace(old, new, 1)})

    def test_changed_csv_or_added_column_is_rejected(self):
        source = fixture()
        for path in preview.TABLES.values():
            for invalid in (source[path].replace(b"Mens E-Mail", b"Womens E-Mail", 1),
                            b"other," + source[path]):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    preview.payload(source | {path: invalid})

    def test_effect_scope_confidence_and_denominators_cannot_drift(self):
        result = preview.payload(fixture())
        for name, key, value in (("primary", "p_bonferroni", 0.2), ("primary", "confidence_level", 0.95),
                                 ("exploratory_regions", "region", "Rural"),
                                 ("exploratory_regions", "n_control", 7001),
                                 ("exploratory_spend", "n_treatment", 1),
                                 ("exploratory_visit", "rate_control", 0.99)):
            with self.subTest(name=name, key=key), patch.dict(result[name][0], {key: value}):
                with self.assertRaises(ValueError):
                    preview.validate_effects(result)

    def test_frozen_sources_checked_before_export_even_if_manifest_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            manifest = json.loads((ROOT / "file_manifest.json").read_bytes())
            target = root / "file_manifest.json"
            target.write_bytes(json.dumps(manifest).encode())
            (root / "reports").mkdir()
            (root / preview.TABLES["primary"]).write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                preview.read_sources(root)
            manifest[preview.TABLES["primary"]] = hashlib.sha256(b"modified").hexdigest()
            target.write_bytes(json.dumps(manifest).encode())
            with self.assertRaisesRegex(ValueError, "frozen Hillstrom"):
                preview.read_sources(root)
            self.assertFalse((root / "preview").exists())

    def test_check_is_read_only_and_default_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = root / preview.OUTPUT
            with self.assertRaisesRegex(ValueError, "Missing"):
                preview.emit(root, b"snapshot", check=True)
            self.assertFalse(path.parent.exists())
            preview.emit(root, b"snapshot", check=False)
            for check in (True, False):
                preview.emit(root, b"snapshot", check)
                with self.assertRaisesRegex(ValueError, "Unexpected"):
                    preview.emit(root, b"changed", check)
                self.assertEqual(path.read_bytes(), b"snapshot")

    def test_redirected_preview_output_fails_before_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = root / preview.OUTPUT
            for kind in ("is_junction", "is_symlink"):
                for item in (path.parent.parent, path.parent, path):
                    with self.subTest(kind=kind, part=item.name), \
                            patch.object(Path, kind, lambda p: p == item, create=True), \
                            self.assertRaisesRegex(ValueError, "Linked preview"):
                        preview.emit(root, b"snapshot", check=False)
            self.assertFalse(path.parent.parent.exists())


if __name__ == "__main__":
    unittest.main()
