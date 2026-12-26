"""Reproduce the seven frozen reports in a new, external directory."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_destination(source, destination):
    dest = destination.resolve()
    if dest.is_relative_to(source.resolve()):
        raise ValueError("Use a new directory outside the source repository")
    if destination.is_symlink() or dest.exists():
        raise ValueError("Use a new directory; existing evidence is preserved")
    for name in ["docs/pre_run_freeze.json", "data/raw/hillstrom.csv",
                 "scripts/analyze.py", "scripts/build_report.py", "scripts/run_offline.py"]:
        if not (source / name).is_file():
            raise ValueError(f"Missing required input: {name}")
    dest.mkdir(parents=True, exist_ok=False)
    # Do not copy reports. Every file compared below must come from this run.
    for folder in ["config", "docs", "data", "scripts", "tests", "history"]:
        shutil.copytree(source / folder, dest / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["requirements.txt", "README.md", "README.zh-CN.md"]:
        shutil.copy2(source / name, dest / name)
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
    summary = re.search(r"^Ran (\d+) tests? in ", output, flags=re.MULTILINE)
    if not summary or int(summary[1]) == 0:
        raise ValueError("No completed unit tests found")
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
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        summary = verify(ROOT, args.destination)
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
