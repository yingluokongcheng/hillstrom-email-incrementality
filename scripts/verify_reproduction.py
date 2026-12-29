"""Reproduce the seven frozen reports in a new, external directory."""

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML_REPORT = "Hillstrom总体效果与地区探索.html"
EXPECTED_OUTPUTS = {
    "bootstrap_group_means.csv",
    "effects_results.json",
    "exploratory_regions.csv",
    "exploratory_spend.csv",
    "exploratory_visit.csv",
    HTML_REPORT,
    "primary_conversion.csv",
}
TEST_LOG = "packaging_test_results.txt"
FREEZE = "docs/pre_run_freeze.json"
PRESERVATION = "docs/audit_preservation.json"
SOURCE = "data/raw/source_manifest.json"
RESULT = "reports/effects_results.json"
FROZEN = {
    "config/execution.json", "docs/EXECUTION_SCOPE.md", "scripts/analyze.py",
    "requirements.txt", "tests/test_inference.py",
}
INPUTS = FROZEN | {
    FREEZE, PRESERVATION, SOURCE, "README.md", "README.zh-CN.md", "Run_analysis.cmd",
    "docs/APPROVED_PLAN_v1.md",
    "scripts/build_report.py", "scripts/download_data.py", "scripts/plot_effects.py",
    "scripts/run_offline.py", "scripts/verify_reproduction.py",
    "tests/test_effect_plot.py", "tests/test_input_guards.py", "tests/test_reproduction.py",
}
PACKAGE_DIRS = ("config/", "docs/", "scripts/", "tests/", "history/effects-v1/")
RAW = {"data/raw/hillstrom.csv": "csv_sha256", "data/raw/hillstrom.source.csv.gz": "download_sha256"}
LOCAL_AUDIT = set(RAW) | {"reports/identical_rows.csv"}
AUDIT = "history/audit/"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_input(source, name, digest=None):
    """Read one package-relative file, rejecting redirection through directory links."""
    if any(not re.fullmatch(r"[\w.-]+", part) or part in (".", "..") for part in name.split("/")):
        raise ValueError("Invalid relative path in package inventory")
    path = source / name
    try:
        if path.resolve() != source.resolve() / name or path.is_symlink():
            raise ValueError(f"Linked input: {name}")
        if not path.is_file():
            raise ValueError(f"Missing required input: {name}")
        data = path.read_bytes()
    except (OSError, RuntimeError):
        raise ValueError(f"Cannot read input: {name}") from None
    if digest is not None and hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {name}")
    return data


def read_record(source, name, digest=None):
    data = read_input(source, name, digest)
    try:
        record = json.loads(data)
    except ValueError:
        raise ValueError(f"Invalid JSON: {name}") from None
    if not isinstance(record, dict):
        raise ValueError(f"Expected a JSON object: {name}")
    return record


def check_runtime(expected):
    """Match the version strings and text-mode newlines used by the frozen analyzer."""
    actual = {"python": platform.python_version()}
    for package in ("numpy", "pandas", "scipy", "statsmodels"):
        try:
            actual[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            actual[package] = "missing"
    if not isinstance(expected, dict) or expected.keys() != actual.keys():
        raise ValueError(f"Invalid environment record: {RESULT}")
    failures = [f"{name} requires {expected[name]}, found {value}"
                for name, value in actual.items() if value != expected[name]]
    if os.linesep != "\r\n":
        failures.append("Windows CRLF text output required")
    if failures:
        raise ValueError("Strict reproduction environment mismatch: " + ", ".join(failures))


def preflight(source):
    """Validate the saved baseline and return only files needed for an isolated rerun."""
    if not __debug__:
        raise ValueError("Run without -O; the frozen checks require assertions")
    manifest_hash = hashlib.sha256(read_input(source, "file_manifest.json")).hexdigest()
    manifest = read_record(source, "file_manifest.json", manifest_hash)
    references = {"reports/" + name for name in EXPECTED_OUTPUTS}
    inputs = INPUTS | {name for name in manifest if name.startswith(PACKAGE_DIRS)}
    for name in sorted(inputs | references):
        if not isinstance(manifest.get(name), str):
            raise ValueError(f"Missing checksum in file_manifest.json: {name}")
    for name in sorted(references - {RESULT}):
        read_input(source, name, manifest[name])
    check_runtime(read_record(source, RESULT, manifest[RESULT]).get("environment"))

    frozen = read_record(source, FREEZE, manifest[FREEZE]).get("sha256")
    if not isinstance(frozen, dict) or frozen.keys() != FROZEN:
        raise ValueError(f"Expected the five frozen inputs in {FREEZE}")
    for name in sorted(FROZEN):
        if frozen[name] != manifest[name]:
            raise ValueError(f"Frozen checksum conflicts with file_manifest.json: {name}")

    audit = read_record(source, PRESERVATION, manifest[PRESERVATION])
    tracked = {name[len(AUDIT):] for name in manifest if name.startswith(AUDIT)}
    if len(audit) != 38 or tracked != audit.keys() - LOCAL_AUDIT or not LOCAL_AUDIT <= audit.keys():
        raise ValueError(f"Expected 38 audit entries matching file_manifest.json in {PRESERVATION}")
    plan = {name: manifest[name] for name in inputs}
    # Preserve the source inventory linked from HISTORY.md. No old reports are copied.
    plan["file_manifest.json"] = manifest_hash
    for name, digest in audit.items():
        if not isinstance(digest, str) or (name in tracked and manifest[AUDIT + name] != digest):
            raise ValueError(f"Invalid or conflicting audit checksum: {AUDIT}{name}")
        plan[AUDIT + name] = digest
    raw = read_record(source, SOURCE, manifest[SOURCE])
    for name, field in RAW.items():
        if raw.get(field) != audit[name]:
            raise ValueError(f"Source and audit checksums disagree: {name}")
        plan[name] = audit[name]
    for name, digest in sorted(plan.items()):
        read_input(source, name, digest)
    return plan


def checked_destination(destination):
    """Verify the requested directory and its parents before copying local data."""
    path = Path(os.path.abspath(destination))
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("Use a new directory without redirected parents")
    if destination.resolve() != path:
        raise ValueError("Use a new directory without redirected parents")
    return path


def prepare_destination(source, destination):
    dest = checked_destination(destination)
    if dest.is_relative_to(source.resolve()):
        raise ValueError("Use a new directory outside the source repository")
    if dest.exists():
        raise ValueError("Use a new directory; existing evidence is preserved")
    plan = preflight(source)
    checked_destination(dest)
    dest.mkdir(parents=True, exist_ok=False)
    # Recheck the exact bytes copied. Never seed reports or include unlisted local files.
    for name, digest in plan.items():
        target = dest / name
        checked_destination(target.parent)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = read_input(source, name, digest)
        checked_destination(target)
        with target.open("xb") as stream:
            stream.write(data)
    (dest / "reports").mkdir()
    return dest


def run_logged(dest, args, log):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONOPTIMIZE": "0"}
    result = subprocess.run(
        [sys.executable, "-B", *args], cwd=dest, capture_output=True,
        text=True, encoding="utf-8", env=env,
    )
    output = result.stdout + result.stderr
    for path in (dest, ROOT, Path(sys.prefix), Path(sys.base_prefix), Path.home()):
        for variant in {str(path), path.as_posix()}:
            output = output.replace(variant, "<local>")
    (dest / log).write_text(output, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Command failed; see {log} in the verification directory")
    return output


def run_tests(dest):
    output = run_logged(dest, ["-m", "unittest", "discover", "-s", "tests", "-v"],
                        f"reports/{TEST_LOG}")
    # unittest adds a suffix to OK for skips and expected failures.
    summary = re.search(r"^Ran (\d+) tests? in \d+(?:\.\d+)?s\r?\n(?:\r?\n)?OK(?:\r?\n)?\Z",
                        output, flags=re.MULTILINE)
    if not summary or int(summary[1]) == 0:
        raise ValueError(f"Expected a complete unit test run with no skips; see reports/{TEST_LOG}")
    return int(summary[1])


def compare_reports(original, generated):
    names = {p.name for p in generated.iterdir()} - {TEST_LOG}
    if names != EXPECTED_OUTPUTS:
        raise ValueError(f"Missing or unexpected output: {sorted(names ^ EXPECTED_OUTPUTS)}")
    compared = []
    for name in sorted(EXPECTED_OUTPUTS):
        path = generated / name
        baseline = original / name
        if not path.is_file() or not baseline.is_file() or path.read_bytes() != baseline.read_bytes():
            raise ValueError(f"Missing or changed reference output: {name}")
        compared.append({"file": name, "sha256": sha(path), "byte_identical": True})
    return compared


def verify_counts(rows, result):
    """Reconcile all ten binary contrasts with the assigned rows, including repeats."""
    treatments = ("Mens E-Mail", "Womens E-Mail")
    control = "No E-Mail"
    regions = ("Urban", "Suburban", "Rural")
    counts, events = Counter(), Counter()
    total = 0
    for row in rows:
        arm = row["segment"]
        area = "Suburban" if row["zip_code"] == "Surburban" else row["zip_code"]
        if arm not in (*treatments, control) or area not in regions:
            raise ValueError("Unrecognized assignment or region")
        total += 1
        for level, outcome in ((None, "conversion"), (area, "conversion"), (None, "visit")):
            if row[outcome] not in ("0", "1"):
                raise ValueError(f"Invalid binary outcome: {outcome}")
            counts[arm, level, outcome] += 1
            events[arm, level, outcome] += int(row[outcome])
    if total != result["n_retained"] or result["rows_dropped"] != 0:
        raise ValueError("Row totals differ from the assigned population")
    for group, levels, outcome in (("primary", (None,), "conversion"),
                                   ("exploratory_regions", regions, "conversion"),
                                   ("exploratory_visit", (None,), "visit")):
        expected = {(t, area) for t in treatments for area in levels}
        for item in result[group]:
            key = item["treatment"], item.get("region")
            if key not in expected or item["control"] != control or item["outcome"] != outcome:
                raise ValueError(f"Duplicate or unexpected comparison in {group}")
            expected.remove(key)
            for role in ("treatment", "control"):
                cell = item[role], key[1], outcome
                if (not counts[cell] or counts[cell] != item["n_" + role]
                        or events[cell] != item["events_" + role]):
                    raise ValueError(f"Assignment or event count mismatch in {group} ({role})")
        if expected:
            raise ValueError(f"Missing comparison in {group}")


def check_scores(dest):
    from scipy import stats
    from statsmodels.stats.proportion import test_proportions_2indep

    sys.path.insert(0, str(dest / "tests"))
    from test_inference import corrected_polynomial_reference

    result = json.loads((dest / "reports/effects_results.json").read_text(encoding="utf-8"))
    assert result["n_retained"] == 64000
    with (dest / "data/raw/hillstrom.csv").open(encoding="utf-8", newline="") as stream:
        verify_counts(csv.DictReader(stream), result)
    checked = []
    for group in ("primary", "exploratory_regions", "exploratory_visit"):
        for r in result[group]:
            assert r["status"] == "ok"
            cells = (r["events_treatment"], r["n_treatment"], r["events_control"], r["n_control"])
            if group == "primary":
                ref = test_proportions_2indep(*cells, value=0, method="score", compare="diff", correction=True)
                assert abs(ref.pvalue - r["p_raw"]) < 1e-12
                assert r["p_bonferroni"] == min(2 * r["p_raw"], 1.0)
                assert (r["ci_low"] > 0 or r["ci_high"] < 0) == r["significant_bonferroni"]
            elif group == "exploratory_regions":
                assert "p_raw" not in r and "p_bonferroni" not in r
            for edge in ["ci_low", "ci_high"]:
                z = corrected_polynomial_reference(*cells, r[edge])
                p = float(2 * stats.norm.sf(abs(z)))
                assert abs(p - (1 - r["confidence_level"])) < 1e-7
            checked.append({"outcome": r["outcome"], "region": r.get("region", "Overall"),
                            "treatment": r["treatment"], "endpoint_reference_passed": True})
    return checked


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.extend(v for k, v in attrs if k == "href" and v and
                              not v.startswith(("http:", "https:", "#")))


def verify(source, destination):
    if not __debug__:
        raise ValueError("Run without -O; the frozen checks require assertions")
    dest = prepare_destination(source, destination)
    reports = dest / "reports"
    tests = run_tests(dest)
    run_logged(dest, ["scripts/run_offline.py"], "run.log")
    compared = compare_reports(source / "reports", reports)
    checked = check_scores(dest)

    preservation = json.loads((dest / "docs/audit_preservation.json").read_text(encoding="utf-8"))
    assert len(preservation) == 38, "Incomplete archived audit inventory"
    for name, digest in preservation.items():
        assert sha(dest / "history/audit" / name) == digest, f"Changed audit file: {name}"

    # The frozen HTML uses these two short names. Supply fresh copies locally.
    shutil.copyfile(reports / TEST_LOG, reports / "test_results.txt")
    links = Links()
    links.feed((reports / HTML_REPORT).read_text(encoding="utf-8"))
    missing = [p for p in links.links if p != "verification.json" and not (reports / p).is_file()]
    assert links.links and not missing, f"Missing local report links: {missing}"

    payload = {
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "tests_passed": True,
        "test_methods": tests,
        "independent_census_passed": True,
        "independent_score_checks": checked,
        "reproduced_outputs": compared,
        "all_byte_identical": True,
        "verification_scope": "Standalone package; original sibling project is not required",
        "archived_audit_files_byte_identical": len(preservation),
        "local_html_links_checked": len(links.links),
        "network_block": "Analysis runner disables Python socket connections and DNS only",
        "published": False,
        "pre_effect_validation_history": (
            "Two synthetic reference failures with statsmodels 0.14.4 and 0.15.0; "
            "nonzero-null library coefficient bug. Kept MN-score direct likelihood solver, "
            "validated with corrected independent polynomial. No tolerance relaxation or effect-driven change."
        ),
    }
    evidence = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    (reports / "verification.json").write_text(evidence, encoding="utf-8")
    (reports / "packaging_verification.json").write_text(evidence, encoding="utf-8")
    return {
        "tests": tests, "reproduced_outputs": len(compared), "independent_score_checks": len(checked),
        "archived_audit_verified": len(preservation), "all_byte_identical": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--destination", type=Path, help="New directory outside the repository")
    mode.add_argument("--preflight-only", action="store_true",
                      help="Validate runtime, inputs and reference reports without writing files")
    args = parser.parse_args()
    try:
        if args.preflight_only:
            plan = preflight(ROOT)
            summary = {
                "preflight_passed": True,
                "archived_audit_verified": sum(name.startswith(AUDIT) for name in plan),
                "frozen_inputs_verified": len(FROZEN),
                "reference_outputs_verified": len(EXPECTED_OUTPUTS),
            }
        else:
            summary = verify(ROOT, args.destination)
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    except OSError as exc:
        parser.error(f"File operation failed ({type(exc).__name__}); check access and destination")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
