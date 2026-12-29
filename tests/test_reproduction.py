"""Exercise the verifier with temporary fixtures, never a recursive test run."""

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_reproduction as verifier


class AssignmentTests(unittest.TestCase):
    def setUp(self):
        arms = ("Mens E-Mail", "Womens E-Mail", "No E-Mail")
        self.rows = []
        self.result = dict(n_retained=18, rows_dropped=0, primary=[],
                           exploratory_regions=[], exploratory_visit=[])
        for arm in arms:
            for area in ("Urban", "Surburban", "Rural"):
                row = dict(segment=arm, zip_code=area, visit=str(int(area != "Rural")),
                           conversion=str(int(area == "Urban" and arm != arms[2])))
                self.rows.extend([row, dict(row)])
        for arm in arms[:2]:
            common = dict(treatment=arm, control=arms[2])
            self.result["primary"].append(dict(**common, outcome="conversion", n_treatment=6,
                                               n_control=6, events_treatment=2, events_control=0))
            self.result["exploratory_visit"].append(dict(**common, outcome="visit", n_treatment=6,
                                                         n_control=6, events_treatment=4, events_control=4))
            for region in ("Urban", "Suburban", "Rural"):
                self.result["exploratory_regions"].append(dict(
                    **common, outcome="conversion", region=region, n_treatment=2, n_control=2,
                    events_treatment=2 if region == "Urban" else 0, events_control=0))

    def test_repeated_rows_count_and_source_spelling_is_normalized(self):
        verifier.verify_counts(iter(self.rows), self.result)
        with self.assertRaises(ValueError):
            verifier.verify_counts(self.rows[1:], self.result)

    def test_each_comparison_must_match_its_own_counts(self):
        for group in ("primary", "exploratory_visit", "exploratory_regions"):
            for item in self.result[group]:
                for field in ("events_control", "n_control", "events_treatment", "n_treatment"):
                    with self.subTest(group=group, field=field), patch.dict(item, {field: item[field] + 1}):
                        with self.assertRaisesRegex(ValueError, "count mismatch"):
                            verifier.verify_counts(self.rows, self.result)

    def test_repeated_or_missing_region_cannot_pass(self):
        regions = self.result["exploratory_regions"]
        with patch.dict(regions[2], region="Suburban"), self.assertRaisesRegex(ValueError, "Duplicate"):
            verifier.verify_counts(self.rows, self.result)
        regions.pop()
        with self.assertRaisesRegex(ValueError, "Missing"):
            verifier.verify_counts(self.rows, self.result)


class ReproductionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "source"
        self.dest = Path(temp.name) / "rerun"
        self.reports = self.source / "reports"
        self.reports.mkdir(parents=True)

    def test_existing_or_nested_destination_rejected_before_copy(self):
        self.dest.mkdir()
        marker = self.dest / "keep"
        marker.write_bytes(b"previous run")
        for target in (self.dest, self.source, self.reports / "nested",
                       self.dest / ".." / "source" / "nested"):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "new directory"):
                verifier.prepare_destination(self.source, target)
        self.assertEqual(marker.read_bytes(), b"previous run")
        self.assertFalse((self.reports / "nested").exists())
        self.assertFalse((self.source / "nested").exists())

    def test_redirected_parent_stops_before_preflight_and_copy(self):
        parent = self.dest.parent
        for kind in ("is_symlink", "is_junction"):
            with self.subTest(kind=kind), patch.object(Path, kind, lambda p: p == parent, create=True), \
                    patch.object(verifier, "preflight") as inspect:
                with self.assertRaisesRegex(ValueError, "redirected"):
                    verifier.prepare_destination(self.source, self.dest)
                inspect.assert_not_called()
                self.assertFalse(self.dest.exists())

    def test_redirect_during_preflight_stops_before_creation(self):
        original = Path.resolve
        target = self.dest
        redirected = False

        def redirect(path, *args, **kwargs):
            if redirected and path == target:
                return target.parent / "elsewhere"
            return original(path, *args, **kwargs)

        def change_parent(source):
            nonlocal redirected
            redirected = True
            return {}

        with patch.object(Path, "resolve", redirect), patch.object(verifier, "preflight", change_parent):
            with self.assertRaisesRegex(ValueError, "redirected"):
                verifier.prepare_destination(self.source, target)
        self.assertFalse(target.exists())
        self.assertFalse((target.parent / "elsewhere").exists())

    def test_empty_partial_extra_and_changed_outputs_fail(self):
        self.dest.mkdir()
        (self.dest / verifier.TEST_LOG).write_bytes(b"not an analysis output")
        with self.assertRaisesRegex(ValueError, "Missing"):
            verifier.compare_reports(self.reports, self.dest)
        for name in verifier.EXPECTED_OUTPUTS:
            (self.reports / name).write_bytes(b"baseline")
            (self.dest / name).write_bytes(b"baseline")
        self.assertEqual(len(verifier.compare_reports(self.reports, self.dest)), 7)
        extra = self.dest / "extra.csv"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "extra.csv"):
            verifier.compare_reports(self.reports, self.dest)
        extra.unlink()
        primary = self.dest / "primary_conversion.csv"
        primary.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            verifier.compare_reports(self.reports, self.dest)
        primary.unlink()
        with self.assertRaisesRegex(ValueError, "primary_conversion.csv"):
            verifier.compare_reports(self.reports, self.dest)

    def test_zero_malformed_or_failed_test_run_rejected(self):
        (self.dest / "reports").mkdir(parents=True)
        for code, message in [(0, "Ran 0 tests in 0.00s\n\nOK\n"), (0, ""),
                              (0, "Ran 4 tests in 0.01s\n"),
                              (0, "Ran 4 tests in 0.01s\n\nOK (skipped=1)\n"),
                              (0, "Ran 4 tests in 0.01s\n\nOK (expected failures=1)\n"),
                              (1, "Ran 4 tests in 0.01s\n\nOK\n")]:
            result = subprocess.CompletedProcess([], code, "", message)
            with self.subTest(message=message), patch.object(subprocess, "run", return_value=result):
                with self.assertRaises((RuntimeError, ValueError)):
                    verifier.run_tests(self.dest)
                self.assertFalse((self.dest / "reports/packaging_verification.json").exists())

    def test_optimized_interpreter_cannot_bypass_checks(self):
        # An existing target also prevents a nested rerun if the -O guard regresses.
        self.dest.mkdir()
        result = subprocess.run(
            [sys.executable, "-B", "-O", "scripts/verify_reproduction.py",
             "--destination", str(self.dest)],
            cwd=ROOT, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"without -O", result.stderr)
        self.assertEqual(list(self.dest.iterdir()), [])

    def make_package(self):
        """Build only synthetic files, including the five untracked cache entries."""
        def put(name, data):
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        def record(name, payload):
            put(name, json.dumps(payload).encode("utf-8"))

        for name in verifier.INPUTS:
            put(name, b"input")
        put("docs/STUDY.md", b"documentation")
        record(verifier.FREEZE, {"sha256": {name: verifier.sha(self.source / name)
                                            for name in verifier.FROZEN}})
        inventory = {}
        for name in verifier.LOCAL_AUDIT | {f"item-{i}" for i in range(35)}:
            put(verifier.AUDIT + name, name.encode())
            inventory[name] = verifier.sha(self.source / verifier.AUDIT / name)
        record(verifier.PRESERVATION, inventory)
        for name in verifier.RAW:
            put(name, name.encode())
        record(verifier.SOURCE, {field: inventory[name] for name, field in verifier.RAW.items()})
        for name in verifier.EXPECTED_OUTPUTS:
            (self.reports / name).write_bytes(b"fixed")
        self.environment = dict(python="3.12.14", numpy="2", pandas="2", scipy="1", statsmodels="0")
        record(verifier.RESULT, {"environment": self.environment})
        self.enterContext(patch.object(verifier.platform, "python_version", return_value="3.12.14"))
        self.enterContext(patch.object(verifier.metadata, "version", side_effect=self.environment.__getitem__))
        self.enterContext(patch.object(verifier.os, "linesep", "\r\n"))
        (self.reports / verifier.HTML_REPORT).write_bytes(
            b'<a href="verification.json">JSON</a><a href="test_results.txt">tests</a>'
        )
        tracked = (verifier.INPUTS | {"docs/STUDY.md"}
                   | {verifier.AUDIT + name for name in inventory.keys() - verifier.LOCAL_AUDIT}
                   | {"reports/" + name for name in verifier.EXPECTED_OUTPUTS})
        record("file_manifest.json", {name: verifier.sha(self.source / name) for name in tracked})

    def test_preflight_only_never_starts_analysis_or_creates_files(self):
        self.make_package()
        before = {p: p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
        with patch.object(verifier, "ROOT", self.source), patch.object(subprocess, "run") as run, \
                patch.object(sys, "argv", ["verify_reproduction.py", "--preflight-only"]), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as output:
            verifier.main()
        run.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), {
            "preflight_passed": True, "archived_audit_verified": 38,
            "frozen_inputs_verified": 5, "reference_outputs_verified": 7,
        })
        self.assertEqual(before, {p: p.read_bytes() for p in self.source.rglob("*") if p.is_file()})

    def test_mismatched_runtime_rejected_before_destination(self):
        self.make_package()
        for key in self.environment:
            with self.subTest(key=key), patch.dict(self.environment, {key: "changed"}), \
                    patch.object(verifier.platform, "python_version", return_value=self.environment["python"]):
                with self.assertRaisesRegex(ValueError, key):
                    verifier.verify(self.source, self.dest)
                self.assertFalse(self.dest.exists())
        with patch.object(verifier.os, "linesep", "\n"), self.assertRaisesRegex(ValueError, "CRLF"):
            verifier.verify(self.source, self.dest)
        self.assertFalse(self.dest.exists())

    def test_changed_or_missing_inputs_and_rewritten_reports_rejected_before_destination(self):
        self.make_package()
        names = (verifier.FROZEN | set(verifier.RAW) | {verifier.AUDIT + name for name in verifier.LOCAL_AUDIT}
                 | {"history/audit/item-34"} | {"reports/" + name for name in verifier.EXPECTED_OUTPUTS})
        for name in sorted(names):
            path = self.source / name
            data = path.read_bytes()
            with self.subTest(name=name):
                path.write_bytes(b"rewritten")
                with self.assertRaises(ValueError) as error:
                    verifier.verify(self.source, self.dest)
                self.assertIn(name, str(error.exception))
                self.assertNotIn(str(self.source), str(error.exception))
                self.assertFalse(self.dest.exists())
                path.write_bytes(data)
        (self.source / "history/audit/reports/identical_rows.csv").unlink()
        with self.assertRaisesRegex(ValueError, "Missing required input: history/audit/reports/identical_rows"):
            verifier.verify(self.source, self.dest)
        self.assertFalse(self.dest.exists())

    def test_unlisted_files_do_not_enter_rerun(self):
        self.make_package()
        extras = ["scripts/notes.py", "tests/test_unlisted.py", "data/raw/other.csv",
                  "docs/notes.md", "history/audit/other.txt"]
        for name in extras:
            (self.source / name).write_bytes(b"local")
        verifier.prepare_destination(self.source, self.dest)
        for name in extras:
            self.assertFalse((self.dest / name).exists())
        self.assertEqual(list((self.dest / "reports").iterdir()), [])
        expected = {"README.md", "README.zh-CN.md", "docs/STUDY.md", "file_manifest.json", "Run_analysis.cmd"}
        for name in expected | set(verifier.RAW) | {verifier.AUDIT + name for name in verifier.LOCAL_AUDIT}:
            self.assertEqual((self.dest / name).read_bytes(), (self.source / name).read_bytes())

    def test_conflicting_manifests_fail_before_copy(self):
        self.make_package()
        path = self.source / "file_manifest.json"
        manifest = json.loads(path.read_bytes())
        for name in ("config/execution.json", "history/audit/item-0"):
            with self.subTest(name=name):
                changed = self.source / name
                original = changed.read_bytes()
                changed.write_bytes(b"new local version")
                # Re-hashing a modified file must not bypass the independent records.
                path.write_text(json.dumps(manifest | {name: verifier.sha(changed)}), encoding="utf-8")
                with self.assertRaises(ValueError) as error:
                    verifier.verify(self.source, self.dest)
                self.assertIn(name, str(error.exception))
                self.assertFalse(self.dest.exists())
                changed.write_bytes(original)

    def test_evidence_is_fresh_local_and_counted_from_discovery(self):
        self.make_package()
        for name in ("packaging_verification.json", verifier.TEST_LOG, "verification.json", "test_results.txt"):
            (self.reports / name).write_bytes(b"historical")
        original = {p.name: p.read_bytes() for p in self.reports.iterdir()}

        def simulate(args, *, cwd, **kwargs):
            self.assertEqual(cwd, self.dest.resolve())
            if "unittest" in args:
                return subprocess.CompletedProcess(args, 0, "", f"{cwd}\nRan 17 tests in 0.01s\n\nOK\n")
            self.assertEqual(args[-1], "scripts/run_offline.py")
            for name in verifier.EXPECTED_OUTPUTS:
                output = cwd / "reports" / name
                self.assertFalse(output.exists())
                output.write_bytes(original[name])
            return subprocess.CompletedProcess(args, 0, str(cwd), "")

        with patch.object(subprocess, "run", side_effect=simulate), \
                patch.object(verifier, "check_scores", return_value=[{}] * 10):
            summary = verifier.verify(self.source, self.dest)
        self.assertEqual(summary["tests"], 17)
        self.assertEqual(original, {p.name: p.read_bytes() for p in self.reports.iterdir()})
        reports = self.dest / "reports"
        evidence = (reports / "packaging_verification.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(evidence)["test_methods"], 17)
        self.assertNotIn("independent_directory", json.loads(evidence))
        self.assertIn("Ran 17 tests", (reports / verifier.TEST_LOG).read_text(encoding="utf-8"))
        for path in [reports / verifier.TEST_LOG, reports / "packaging_verification.json", self.dest / "run.log"]:
            self.assertNotIn(str(self.dest.resolve()), path.read_text(encoding="utf-8"))
        for name in ["verification.json", "test_results.txt"]:
            self.assertEqual((reports / name).read_bytes(), (reports / f"packaging_{name}").read_bytes())


if __name__ == "__main__":
    unittest.main()
