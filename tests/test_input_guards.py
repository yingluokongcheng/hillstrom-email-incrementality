"""Exercise the entry points with synthetic inputs and no network or saved reports."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class InputGuards(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("scripts", "data/raw", "docs", "config", "reports"):
            (self.root / name).mkdir(parents=True)
        for name in ("download_data.py", "run_offline.py"):
            shutil.copyfile(SCRIPTS / name, self.root / "scripts" / name)

    def run_script(self, name, error=None, optimize=False, extra=()):
        args = [sys.executable, "-B", "-O" if optimize else "-E", f"scripts/{name}.py"]
        args.extend(extra)
        result = subprocess.run(args, cwd=self.root, capture_output=True)
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error.encode(), result.stderr)
            self.assertNotIn(str(self.root).encode(), result.stderr)

    def test_redirected_parent_is_rejected_before_any_file_is_read(self):
        # Simulate directory redirection without creating a link or requiring privileges.
        spec = importlib.util.spec_from_file_location("cache_restore", SCRIPTS / "download_data.py")
        loader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(loader)
        loader.ROOT = self.root.resolve()
        for name in ("data/raw", "docs", "history/audit/data", "history/audit/reports"):
            parent = loader.ROOT / name

            def redirected(path):
                return loader.ROOT / "outside" if path == parent else path

            with self.subTest(name=name), patch.object(Path, "resolve", redirected), \
                    patch.object(sys, "argv", ["download_data.py", "--offline"]), \
                    patch.object(Path, "read_text", side_effect=AssertionError("early read")), \
                    patch.object(Path, "write_bytes", side_effect=AssertionError("early write")), \
                    self.assertRaisesRegex(loader.CacheError, "Linked cache location"):
                loader.main()
        self.assertFalse((self.root / "history").exists())
        self.assertFalse((self.root / "outside").exists())

    def test_offline_missing_archive_stops_before_reading_a_url_or_writing(self):
        raw = self.root / "data/raw"
        manifest = raw / "source_manifest.json"
        manifest.write_bytes(b"{}")  # No source URL to fall back to.
        (self.root / "docs/audit_preservation.json").write_bytes(b"{}")
        self.run_script("download_data", "No download attempted", extra=("--offline",))
        self.assertEqual(list(raw.iterdir()), [manifest])
        self.assertFalse((self.root / "history").exists())

    def test_downloader_validates_before_writing_even_under_optimization(self):
        csv = b"x\n1\n2\n1\n"
        packed = gzip.compress(csv)
        extract = b"csv_line,x\n2,1\n4,1\n"
        raw = self.root / "data/raw"
        (raw / "hillstrom.source.csv.gz").write_bytes(packed)
        manifest = raw / "source_manifest.json"
        source = {"download_sha256": digest(packed), "csv_sha256": digest(csv)}
        audit = self.root / "history/audit"
        record = audit / "reports/identical_rows.csv"
        record.parent.mkdir(parents=True)
        record.write_bytes(b"changed")
        (self.root / "docs/audit_preservation.json").write_text(
            json.dumps({"reports/identical_rows.csv": digest(extract)}), encoding="utf-8"
        )
        for changes, error in (({"download_sha256": "bad"}, "Compressed source"),
                               ({"csv_sha256": "bad"}, "CSV differs"),
                               ({}, "Changed cache: history/audit/reports/identical_rows.csv")):
            with self.subTest(error=error):
                manifest.write_text(json.dumps(source | changes), encoding="utf-8")
                self.run_script("download_data", error, optimize=True)
                self.assertFalse((raw / "hillstrom.csv").exists())
                self.assertFalse((audit / "data").exists())
                self.assertEqual(record.read_bytes(), b"changed")
        record.unlink()
        self.run_script("download_data", extra=("--offline",))
        self.run_script("download_data")  # A complete local cache is also reusable by default.
        self.assertEqual(record.read_bytes(), extract)
        for folder in (raw, audit / "data/raw"):
            self.assertEqual((folder / "hillstrom.csv").read_bytes(), csv)
            self.assertEqual((folder / "hillstrom.source.csv.gz").read_bytes(), packed)

    def test_offline_preflight_runs_before_either_script(self):
        analyze = "scripts/analyze.py"
        report = "scripts/build_report.py"
        freeze = "docs/pre_run_freeze.json"
        config = "config/execution.json"
        for name in (analyze, report):
            (self.root / name).write_text(
                f"from pathlib import Path\nPath('reports/{Path(name).stem}').touch()\n", encoding="utf-8"
            )
        (self.root / config).write_bytes(b"{}")
        (self.root / "data/raw/hillstrom.csv").write_bytes(b"x\n1\n")
        hashes = {name: digest((self.root / name).read_bytes()) for name in (analyze, config)}
        (self.root / freeze).write_text(json.dumps({"sha256": hashes}), encoding="utf-8")
        reports = self.root / "reports"
        self.run_script("run_offline", "without -O", optimize=True)
        self.assertEqual(list(reports.iterdir()), [])
        for name in (analyze, report, freeze):
            with self.subTest(missing=name):
                path = self.root / name
                data = path.read_bytes()
                path.unlink()
                self.run_script("run_offline", f"Missing required input: {name}")
                self.assertFalse(path.exists())
                self.assertEqual(list(reports.iterdir()), [])
                path.write_bytes(data)
        (self.root / config).write_bytes(b'{"changed":true}')
        self.run_script("run_offline", f"Frozen input changed: {config}")
        self.assertEqual(list(reports.iterdir()), [])
        (self.root / config).write_bytes(b"{}")
        self.run_script("run_offline")
        self.assertEqual({p.name for p in reports.iterdir()}, {"analyze", "build_report"})


if __name__ == "__main__":
    unittest.main()
