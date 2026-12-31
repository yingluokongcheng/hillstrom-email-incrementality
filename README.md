# Hillstrom Email Incrementality

A reproducible analysis of a three-arm email experiment, separating overall incremental purchase effects from exploratory regional differences.

**[Open the interactive case](https://yingluokongcheng.github.io/hillstrom-email-incrementality/)** · [Business case](docs/BUSINESS_CASE.md) · [中文说明](README.zh-CN.md) · [Study design and results](docs/STUDY.md) · [Code and project structure](docs/STRUCTURE.md) · [Data and reproduction](docs/REPRODUCIBILITY.md)

> [Public repository](https://github.com/yingluokongcheng/hillstrom-email-incrementality) · [Earlier snapshot](https://github.com/yingluokongcheng/hillstrom-email-incrementality/tree/0db7d606f8d60afabfb0764fee193663a2cf0576). The offline checks preserve the frozen analysis and all reported results.

## Research question

Does assigning customers to a merchandise email increase their two-week purchase rate compared with no email? Where do the adjusted intervals fall relative to a **+0.10 percentage-point scenario benchmark**? Urban, suburban and rural breakdowns are exploratory; they do not measure city-specific preferences or establish regional differences.

This portfolio project analyzes the historical, public Hillstrom dataset. It does not claim a newly conducted experiment or deployed business uplift.

## Try the campaign decision

[![Hillstrom interactive case with two purchase effects and a shared no-email control](docs/images/case-en.jpg)](https://yingluokongcheng.github.io/hillstrom-email-incrementality/)

**Would you send if you needed 20 extra purchasers per 10,000 assignments?** The men's merchandise interval clears that threshold. The women's interval includes it. The purchase effects and intervals come from the historical experiment. The simulator uses hypothetical audience size, contact cost and contribution per extra buyer. Its dollar amounts are conditional estimates. The experiment did not measure profit. The follow-up experiment is a proposal. [Walkthrough and calculation details](docs/PREVIEW.md).

From the project root, run `python -m http.server 8786 --bind 127.0.0.1 --directory preview` and open `http://127.0.0.1:8786/`. The English and Chinese views use bundled summaries. No row-level data or statistical packages are required to browse the case.

## What would change the decision?

![Purchase rate differences versus no email. Both overall intervals clear the scenario benchmark. The rural women’s merchandise interval includes zero.](docs/effects.svg)

**What would the estimates mean per 10,000 assignments?** On this scale, the scenario benchmark is 10 additional purchasers. Multiplying the saved rate differences and interval endpoints by 10,000 gives the following estimates.

| Merchandise email vs. no email | Estimated additional purchasers | Adjusted 97.5% interval |
|---|---:|---:|
| Men's | 68.1 | 47.7 to 89.2 |
| Women's | 31.1 | 12.8 to 49.9 |

These are scaled estimates for the original study. The lower bound for women's merchandise clears the scenario by only about 2.8 purchasers per 10,000 assignments. Before expanding either campaign, set a threshold using margin and contact costs, keep a no-email control and measure unsubscribes. The regional estimates alone cannot justify different targeting rules.

[Overall estimates](reports/primary_conversion.csv) · [All six regional comparisons](reports/exploratory_regions.csv) · [Chart source](scripts/plot_effects.py)

## My analytical decisions

I agreed to prioritize the overall effect and treat regional comparisons as exploratory. I accepted +0.10 percentage points as a scenario benchmark. I asked to retain all identical rows and report negative or statistically nonsignificant findings.

I asked for a clear distinction between the simulator’s assumptions and the original experiment results. The [original estimates](reports/primary_conversion.csv) stay fixed as the cost assumptions change. Codex assisted with the [analysis code](scripts/analyze.py), simulator, tests and documentation.

## What this project demonstrates

- **Experiment analysis:** define the assignment-based population, outcome, estimand and comparison family before effect estimation.
- **Data quality:** audit allocation ratios, missing values, outcome logic, baseline balance and identical records without silently deleting ambiguous observations.
- **Statistical inference:** estimate absolute effects, invert corrected score tests, control two primary comparisons and distinguish statistical evidence from practical benchmarks.
- **Reproducible engineering:** freeze scientific settings, test numerical inference independently, validate source hashes and reproduce the report offline.

## Main findings

All **64,000 rows** are retained. The outcome is a recorded purchase within the source's two-week follow-up; the denominator includes everyone in the assigned arm, not just email openers or visitors.

| Assigned arm | Purchasers / assigned | Purchase rate |
|---|---:|---:|
| Men's merchandise email | 267 / 21,307 | 1.2531% |
| Women's merchandise email | 189 / 21,387 | 0.8837% |
| No email | 122 / 21,306 | 0.5726% |

| Comparison vs. no email | Absolute effect (pp) | Bonferroni-adjusted interval | Adjusted p-value |
|---|---:|---:|---:|
| Men's merchandise email | +0.6805 | [+0.4771, +0.8922] | 3.0484e-13 |
| Women's merchandise email | +0.3111 | [+0.1277, +0.4992] | 0.0003143 |

**pp = percentage points.** The adjusted p-values test zero difference. The two approximate 97.5% score intervals use a Bonferroni adjustment for a 5% family error rate. The +0.10 pp scenario is compared with the interval bounds only. Both lower bounds exceed the fixed +0.10 pp scenario benchmark, conditional on the source and independence assumptions. The women's-email lower bound is close to the benchmark. This is neither a profit estimate nor a direct test of superiority between campaigns. Campaign names describe merchandise, not customer gender.

All six regional estimates are retained. For example, the rural women's-email estimate is +0.3349 pp with an exploratory nominal 95% interval of **[−0.1599, +0.8464] pp**. It leaves meaningful negative and positive effects plausible; it does not establish zero effect or regional heterogeneity.

Secondary visits and all-assigned-customer mean spend are exploratory. Mean spend differences are +$0.7698 and +$0.4244 per assigned customer; these are revenue-like outcomes, not profit. See [complete results and interpretation](docs/STUDY.md), [machine-readable results](reports/effects_results.json) and the [Chinese HTML report](reports/Hillstrom总体效果与地区探索.html) (download and open locally).

## Analysis workflow

Source and checksum → sample audit → fixed execution settings → overall inference → exploratory breakdowns → independent verification and offline report.

The primary estimator is the absolute purchase-rate difference with Miettinen–Nurminen corrected score inference. Secondary mean-spend intervals use 20,000 within-arm bootstrap draws, fixed seed 20261017, all zeros included and no trimming. No deduplication, imputation, covariate adjustment or outcome-driven method selection is performed.

The [execution record](docs/EXECUTION_SCOPE.md) documents a statistical-library issue found during synthetic validation and the independently checked implementation used instead. [Pre-run hashes](docs/pre_run_freeze.json) preserve the scientific code and settings. Outcome counts had already been seen during audit: this is a fixed retrospective analysis, **not blinded or pristine preregistered research**.

## Run locally

The HTML reports preserve the publication status recorded at the time of analysis. Use the repository README for current instructions.

**Quick check with no raw data.** From the repository root, run `python scripts/plot_effects.py --check`. It reads the saved results, reconciles regional counts with the three assigned arms, checks the two confidence levels and verifies the bundled SVG. Omit `--check` to regenerate the figure. This step uses only the Python standard library and performs no new statistical tests.

### Strict reproduction with an existing local cache

Run from the repository root. The frozen JSON records **Python 3.12.14** and four package versions. The original JSON and HTML use **Windows CRLF** line endings. Another Python patch level or LF output can change file bytes even when estimates agree. The strict verifier checks these requirements first. Keep the saved reports and `file_manifest.json` intact.

The examples use an existing Windows environment with [the pinned dependencies](requirements.txt). Substitute its Python executable if it is outside this project. Place the verified archive at `data/raw/hillstrom.source.csv.gz` in a private working copy. Skip the first command if all five [local files](docs/REPRODUCIBILITY.md#source) are present.

```powershell
.\.venv\Scripts\python.exe -B scripts/download_data.py --offline
.\.venv\Scripts\python.exe -B scripts/verify_reproduction.py --preflight-only
.\.venv\Scripts\python.exe -B scripts/verify_reproduction.py --destination ../hillstrom-reproduction-check
```

1. **Restore** fills missing cache files from the compressed archive. With `--offline` it stops if the archive is missing. It does not fetch or overwrite files.
2. **Preflight** checks versions, source and audit hashes, five frozen files and seven reference outputs without creating a destination. Missing files stop verification. Run without `-O`.
3. **Reproduce** repeats preflight, runs tests and rebuilds seven outputs in a new external directory. Use a fresh destination each time. Choose an ordinary local folder. The verifier rejects Windows directory junctions and symbolic links along the destination path. Expect `all_byte_identical` to be true, 10 independent score checks and 38 verified audit files. This checks the archived audit by hash. It does not rerun the original audit.

Keep both copies private because they contain row-level data. Open `../hillstrom-reproduction-check/reports/Hillstrom总体效果与地区探索.html` after success. The destination’s `reports/packaging_verification.json` records this run. The source repository retains earlier evidence. [Reproduction details and source provenance](docs/REPRODUCIBILITY.md).

### First setup with internet access

Use this separate path only if dependencies or the compressed source are missing. On Windows, start with Python 3.12.14 and a new working copy. Run the **root** downloader. The archived audit README describes the original project layout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_data.py
```

Continue with preflight and reproduction above. `Run_analysis.cmd` and `scripts/run_offline.py` are optional in-place rebuilds that replace seven reports. Keep an untouched reference copy. macOS and Linux have not been tested. The saved-chart check is independent of the strict Windows comparison.

## Limits of the evidence

- No customer IDs, allocation/delivery logs or individual timestamps: independent identities, original randomization and complete follow-up cannot be independently verified.
- 7,634 rows belong to 1,072 identical full-row patterns. Similar records do not prove duplicate people; actual repeated customers would make nominal intervals too narrow. All rows remain in the analysis.
- No cost, margin, unsubscribe or long-term outcomes: the +0.10 pp benchmark is a scenario, not a validated profitability threshold.
- Regional intervals are nominal and exploratory. No interaction test or subgroup targeting recommendation is made.
- The downloaded mirror matches recorded hashes; it was not byte-compared with the author's inaccessible original CSV endpoint.

## Reviewable evidence

- [Original audit](history/audit/README.md), [audit tables](history/audit/reports/audit_results.json), and [sample-size scenarios](history/audit/reports/scenario_power.csv).
- [Primary results](reports/primary_conversion.csv), [all regions](reports/exploratory_regions.csv), [visits](reports/exploratory_visit.csv), [mean spend](reports/exploratory_spend.csv), and [bootstrap group means](reports/bootstrap_group_means.csv).
- [Original verification](reports/verification.json), [portable verification](reports/packaging_verification.json), and [history/preservation policy](docs/HISTORY.md).

Data attribution: [Kevin Hillstrom's original challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html), accessed through the documented [scikit-uplift dataset mirror](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_hillstrom.html). No data redistribution license or new license for third-party material is asserted.
