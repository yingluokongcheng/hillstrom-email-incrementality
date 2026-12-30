"""Bundle verified Hillstrom summary tables for the static case, without raw records."""
import argparse
import csv
import hashlib
import io
import json
import math
from itertools import product
from pathlib import Path

from plot_effects import REGIONS, TREATMENTS, intervals, reconcile
from verify_reproduction import read_input, read_record

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "preview/data/aggregates.js"
AUDIT = "history/audit/reports/"
EFFECTS = "reports/effects_results.json"
TABLES = {
    "primary": "reports/primary_conversion.csv",
    "exploratory_regions": "reports/exploratory_regions.csv",
    "exploratory_visit": "reports/exploratory_visit.csv",
    "exploratory_spend": "reports/exploratory_spend.csv",
}
SCENARIOS = {
    "power": AUDIT + "scenario_power.csv",
    "mde": AUDIT + "scenario_mde.csv",
    "required": AUDIT + "scenario_required_n.csv",
}
INPUTS = (*TABLES.values(), *SCENARIOS.values(), EFFECTS, AUDIT + "audit_results.json",
          "config/plan.json", "config/execution.json")
# SHA-256 of the sorted, compact JSON map of these 11 paths and their SHA-256 values
# in commit 34eb994c. This stays fixed when the package inventory gains new files.
SNAPSHOT = "fe4e206cd6c6b94a82dbce021dda40deea8e438508ba19e97ecdf77ef088c66d"
AUDIT_FIELDS = (
    "n", "missing_cells", "anomaly_flags", "identical_rows_all_members",
    "identical_row_patterns", "identical_rows_excess", "baseline_max_abs_smd",
    "baseline_features_abs_smd_over_0_1", "customer_id_available", "rows_dropped",
    "rows_imputed", "minimum_overall_outcome_cell", "minimum_region_outcome_cell",
)
COMMON = ("treatment", "control", "n_treatment", "n_control", "difference",
          "confidence_level", "ci_low", "ci_high")
BINARY = COMMON + ("outcome", "events_treatment", "events_control", "rate_treatment",
                   "rate_control", "status")
FIELDS = {
    "primary": BINARY + ("z", "p_raw", "p_bonferroni", "significant_bonferroni", "delta_per_10000"),
    "exploratory_regions": ("region",) + BINARY,
    "exploratory_visit": BINARY,
    "exploratory_spend": COMMON + ("mean_treatment", "mean_control", "resamples"),
}


def read_sources(root):
    manifest = read_record(root, "file_manifest.json")
    subset = {name: manifest[name] for name in INPUTS}
    encoded = json.dumps(subset, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(encoded).hexdigest() != SNAPSHOT:
        raise ValueError("The package no longer references the frozen Hillstrom summaries")
    return {name: read_input(root, name, digest) for name, digest in subset.items()}


def records(data, columns):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    if not reader.fieldnames or sorted(reader.fieldnames) != sorted(columns):
        raise ValueError("Unexpected CSV columns")
    return list(reader)


def comparisons(group, rows, data):
    """Reconcile the CSV export at its original %.15g precision, then keep JSON precision."""
    columns = FIELDS[group]
    extra = {"primary": ("interpretation",), "exploratory_spend": ("method",)}.get(group, ())
    table = records(data, columns + extra)
    if len(rows) != len(table):
        raise ValueError(f"Wrong row count for {group}")
    for row, saved in zip(rows, table):
        csv_row = {k: format(v, ".15g") if isinstance(v, float) else str(v) for k, v in row.items()}
        if csv_row != saved:
            raise ValueError(f"CSV and JSON disagree for {group}")
    return [{k: row[k] for k in columns} for row in rows]


def validate_effects(result):
    for name in TABLES:
        expected = list(product(TREATMENTS, REGIONS if name == "exploratory_regions" else (None,)))
        if [(r["treatment"], r.get("region")) for r in result[name]] != expected:
            raise ValueError(f"Unexpected comparison or order in {name}")
    intervals(result["primary"], True)
    intervals(result["exploratory_regions"], False)
    reconcile(result)
    arms = {}
    for name in TABLES:
        for row in result[name]:
            if row["control"] != "No E-Mail" or not row["ci_low"] <= row["difference"] <= row["ci_high"]:
                raise ValueError("Invalid control or interval")
            if name != "primary" and row["confidence_level"] != 0.95:
                raise ValueError("Exploratory intervals must be nominal 95%")
            if name == "exploratory_spend":
                diff = row["mean_treatment"] - row["mean_control"]
                if row["resamples"] != 20000 or not math.isclose(diff, row["difference"], abs_tol=1e-14):
                    raise ValueError("Unexpected spend contrast")
            else:
                expected = "visit" if name == "exploratory_visit" else "conversion"
                if row["status"] != "ok" or row["outcome"] != expected:
                    raise ValueError("Unexpected binary outcome")
                for arm in ("treatment", "control"):
                    n, events = row["n_" + arm], row["events_" + arm]
                    if not 0 <= events <= n or n <= 0 or row["rate_" + arm] != events / n:
                        raise ValueError("Counts disagree with rates")
                if row["difference"] != row["rate_treatment"] - row["rate_control"]:
                    raise ValueError("Rates disagree with difference")
            if name == "primary":
                if (row["p_bonferroni"] != min(2 * row["p_raw"], 1)
                        or row["significant_bonferroni"] != (row["p_bonferroni"] < 0.05)
                        or row["delta_per_10000"] != 10000 * row["difference"]):
                    raise ValueError("Inconsistent primary inference or units")
            if name != "exploratory_regions":
                for arm in ("treatment", "control"):
                    label, n = row[arm], row["n_" + arm]
                    if arms.setdefault(label, n) != n:
                        raise ValueError("Inconsistent assignment totals")


def scenarios(sources, plan, primary):
    """Keep only the precomputed overall grid. Never interpolate power or extrapolate MDE."""
    baselines, deltas, targets = plan["baseline_rates"], plan["effects"], plan["powers"]
    sizes = {r["treatment"]: (r["n_treatment"], r["n_control"]) for r in primary}
    specs = {
        "power": (("treatment", "baseline_scenario", "delta_scenario"),
                  (TREATMENTS, baselines, deltas),
                  ("population", "n_treatment", "n_control", "alpha", "power_approx")),
        "mde": (("treatment", "baseline_scenario", "target_power"),
                (TREATMENTS, baselines, targets), ("population", "mde_probability")),
        "required": (("baseline_scenario", "delta_scenario", "target_power"),
                     (baselines, deltas, targets), ("n_per_arm_equal", "n_three_arms_equal")),
    }
    tables = {}
    for name, (keys, grid, other) in specs.items():
        remaining = set(product(*grid))
        tables[name] = []
        for record in records(sources[SCENARIOS[name]], keys + other):
            if record.get("population", "Overall") != "Overall":
                continue
            row = {k: v if k in ("population", "treatment") else int(v) if k.startswith("n_")
                   else float(v) for k, v in record.items()}
            key = tuple(row[k] for k in keys)
            if key not in remaining:
                raise ValueError(f"Duplicate or unexpected {name} scenario")
            remaining.remove(key)
            if name == "power":
                if ((row["n_treatment"], row["n_control"]) != sizes[row["treatment"]]
                        or row["alpha"] != 0.025 or not 0 <= row["power_approx"] <= 1):
                    raise ValueError("Invalid historical power scenario")
            elif name == "mde":
                if not 0 < row["mde_probability"] <= 1:
                    raise ValueError("Invalid historical MDE")
            elif row["n_per_arm_equal"] <= 0 or row["n_three_arms_equal"] != 3 * row["n_per_arm_equal"]:
                raise ValueError("Invalid equal allocation")
            tables[name].append(row)
        if remaining:
            raise ValueError(f"Missing {name} scenario")
    return tables


def payload(sources):
    report = json.loads(sources[EFFECTS])
    plan = json.loads(sources["config/plan.json"])
    audit = json.loads(sources[AUDIT + "audit_results.json"])
    if (report["execution_sha256"] != hashlib.sha256(sources["config/execution.json"]).hexdigest()
            or audit["plan_sha256"] != hashlib.sha256(sources["config/plan.json"]).hexdigest()
            or report["data_sha256"] != audit["raw_sha256"]):
        raise ValueError("Source or design mismatch between the audit and effects report")
    if not (report["n_retained"] == audit["n"] == plan["expected_n"] == 64000
            and report["rows_dropped"] == audit["rows_dropped"] == 0
            and report["identical_rows_retained"] == audit["identical_rows_all_members"]
            and report["benchmark"] == plan["scenario_benchmark"] == 0.001):
        raise ValueError("Population or study benchmark mismatch")
    result = {key: report[key] for key in ("n_retained", "rows_dropped", "benchmark")}
    result["audit"] = {k: audit[k] for k in AUDIT_FIELDS}
    result["audit"]["srm"] = {k: audit["srm"][k] for k in ("chi2", "df", "p", "threshold")}
    for name, file in TABLES.items():
        result[name] = comparisons(name, report[name], sources[file])
    validate_effects(result)
    result.update(scenarios(sources, plan, result["primary"]))
    return result


def encode(result):
    data = json.dumps(result, allow_nan=False, separators=(",", ":"))
    return ("globalThis.HILLSTROM = " + data + ";\n").encode("utf-8")


def emit(root, data, check):
    """Reject redirected paths. Never overwrite a modified snapshot or any existing file."""
    path = root / OUTPUT
    for part in (path.parent.parent, path.parent, path):
        if (part.is_symlink() or getattr(part, "is_junction", lambda: False)()
                or part.resolve() != part):
            raise ValueError(f"Linked preview path blocked: {part.name}")
    if path.exists():
        if not path.is_file() or path.read_bytes() != data:
            raise ValueError(f"Unexpected {OUTPUT}. Inspect and move the old file before rebuilding")
    elif check:
        raise ValueError(f"Missing {OUTPUT}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.parent.resolve() != path.parent:
            raise ValueError("Redirected output directory")
        with path.open("xb") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the bundled data without writing")
    args = parser.parse_args()
    try:
        result = payload(read_sources(ROOT))
        emit(ROOT, encode(result), args.check)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, csv.Error) as error:
        parser.error(str(error))
    print(f"Verified {OUTPUT} against {len(INPUTS)} frozen files")


if __name__ == "__main__":
    main()
