# Data provenance and reproduction

Use the commands in the [README](../README.md#run-locally). The first install and explicit data download require internet access. With the pinned environment and verified data cache present, the analysis runner and static reports work offline. Only Windows with Python 3.12 has been exercised here; an isolated directory rerun uses the existing pinned runtime, not an independently installed machine.

## Source

- Author: [Kevin Hillstrom's 2008 challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html).
- Documented mirror: [scikit-uplift fetch_hillstrom](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_hillstrom.html).
- Frozen download URL and metadata: [source_manifest.json](../data/raw/source_manifest.json).
- Gzip SHA-256: `bab6578f60db5d792f1c2372c502f029152a5249cf5ea84390f3b7f885d7234f`.
- Decoded CSV SHA-256: `00a6a868e05a9ffe7382da51629f6d6dce88c5acfc945e79d314ebc78fd3a2c0`.

The original author endpoint failed TLS validation. No TLS checks were bypassed. The mirror matches the recorded hashes and documented compressed MD5, but equality to the author's original bytes was not established. Data redistribution permission was not established, so raw rows and the row-level duplicate extract are excluded from the public repository bundle. Source attribution is not a license grant.

`scripts/download_data.py` restores these five generated files, checks exact content, and refuses changed caches:

```text
data/raw/hillstrom.csv
data/raw/hillstrom.source.csv.gz
history/audit/data/raw/hillstrom.csv
history/audit/data/raw/hillstrom.source.csv.gz
history/audit/reports/identical_rows.csv
```

The downloader validates the input hashes, regenerates the last file in memory and checks existing copies before writing any missing files. A conflicting copy stops restoration. Existing copies are never overwritten. Historical source metadata is left unchanged. Archived audit links to that extract become available after this step. All aggregate results and all reported regions are included without downloading data. No secret or cloud account is needed.

## Verification

For a review without raw data, run `python scripts/plot_effects.py --check` against the saved JSON. The plot checks group counts and the assigned denominators, keeps the two primary comparisons separate from all six regional comparisons and converts proportions to percentage points. It does not recompute the score intervals.

For a full check, run `python scripts/verify_reproduction.py --destination ../hillstrom-reproduction-check` after data restoration. Choose an unused path outside the repository. Run this **before** any in-place rebuild, so the repository's original reports remain the reference. The destination includes local raw inputs and must stay private.

1. The verifier copies code, settings, restored inputs and archived material to the new destination. Its current `reports/` starts empty.
2. It discovers the tests in the new copy and records the actual count. It runs the frozen analysis with Python socket/DNS calls disabled and requires exactly the seven expected outputs. Missing, extra or changed outputs fail verification.
3. It independently checks ten score intervals, recounts purchases and visits from the raw CSV by assigned arm and purchases by region and verifies all 38 archived audit files against their hashes.
4. In the **destination** only, see `run.log`, `reports/packaging_verification.json` and `reports/packaging_test_results.txt`. The short names `verification.json` and `test_results.txt` in that reports folder support existing HTML links. Repository evidence remains untouched. Use a different new directory to investigate a failed run.

The seven deterministic files are primary, regional, visit and spend CSVs; bootstrap group means; results JSON; and Chinese effect HTML. Verification timestamps and test timings vary by run. The new verification JSON omits local directory paths. See the [historical checksums](HISTORY.md) for differences between original and redacted records. The archived audit scripts preserve historical local assumptions; use the root verifier for portability.

The [pre-run freeze](pre_run_freeze.json) covers the original execution settings, scope document, analysis code, dependency requirements and inference tests. The offline launcher requires both analysis and report scripts and the existing freeze record. It refuses optimized Python and checks the analyzer and settings before launch. A mismatch stops analysis. Do not rewrite hashes merely to bypass this guard.

If data download fails, retry the explicit download once connectivity is restored; do not substitute another dataset or disable TLS. If a checksum or statistical check fails, retain the failure and inspect it before interpreting results. Run normal Python without `-O`, since audit assertions enforce these checks.
