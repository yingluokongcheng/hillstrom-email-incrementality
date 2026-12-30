# Should we expand the email campaign?

Both merchandise emails increased the recorded purchase rate relative to the shared no-email group under the study assumptions. For a rollout, the harder question is whether enough extra customers would buy to cover the cost of contact. The decision also depends on returns, margin and unsubscribes. The historical study cannot answer those questions on its own.

[English project overview](../README.md) · [中文说明](../README.zh-CN.md) · [One-page business case](BUSINESS_CASE.md) · [Study design](STUDY.md)

## Open the case locally

From the repository root, serve only the five files under [preview](../preview/). The case includes its own charts and summary tables. No customer data, installation, third-party scripts or account is needed to browse it.

```sh
python -m http.server 8786 --bind 127.0.0.1 --directory preview
```

Open `http://127.0.0.1:8786/` in a modern browser with JavaScript enabled. Select **中文** to switch the whole case to Chinese. Use Ctrl+C in the server terminal when finished. Links labeled **Source** and the references at the foot of each section open GitHub and require internet access.

![Overview of two historical purchase effects, with adjusted intervals and the benchmark of ten per ten thousand](images/case-en.jpg)

## A two-minute walkthrough

1. **Overview** — Toggle between additional purchasers per 10,000 assignments and percentage points. The study benchmark of 10 per 10,000 equals +0.10 percentage points. The chart uses the same unrounded estimates in both views.
2. **Design** — Inspect the denominators. All 64,000 assigned rows remain, including 7,634 rows in identical patterns. Customer IDs and delivery logs are unavailable. Allocation and balance diagnostics cannot establish unique customers or verify the assignment process.
3. **Evidence** — The two prespecified comparisons share a control. The approximate 97.5% corrected score intervals use Bonferroni to control a 5% family error rate. The adjusted p-values test zero difference. Comparing an interval with a chosen threshold does not rerun a test or rank the campaigns.
4. **Decision lab** — Move the threshold and inspect cost scenarios. The last section proposes a follow-up experiment. No new campaign has been run.
5. **Regions** — Keep all six nominal 95% intervals visible and select an area to inspect its counts. The rural women's merchandise interval includes both negative and positive effects. The analysis provides no test of treatment-by-region interaction or basis for targeting a particular area.

### Change the decision rule

| Minimum extra purchasers per 10,000 | Men's merchandise vs. no email | Women's merchandise vs. no email |
|---:|---|---|
| 10 · original scenario | Entire interval above | Entire interval above |
| 20 · alternative | Entire interval above | Threshold inside interval |
| 60 · alternative | Threshold inside interval | Entire interval below |

An endpoint equal to the threshold counts as unresolved. These classifications use the saved [full-precision estimates](../reports/effects_results.json). The [CSV export](../reports/primary_conversion.csv) displays 15 significant digits. The historical intervals and p-values stay fixed.

### Model contribution with hypothetical inputs

![Cost simulator with assumed volume, contact cost, contribution per extra buyer and two conditional net contribution estimates](images/cost-en.jpg)

The example assumes **100,000 assignments per alternative, $0.02 per assignment and $15 contribution per incremental purchaser**. These are illustrative USD inputs. Each card represents a separate proposal for the same audience size. Do not add them together.

- **Modeled net contribution** = assignments × (purchase probability difference × contribution per extra purchaser − cost per assignment).
- **Break-even lift per 10,000** = 10,000 × cost per assignment ÷ contribution per extra purchaser. The default is about **13.33**. It is independent of the threshold slider.
- **Endpoint scenarios** substitute the unrounded historical interval endpoints while holding the three inputs fixed. Amounts round only for display.

| Alternative | Lower endpoint | Point estimate | Upper endpoint |
|---|---:|---:|---:|
| Men's merchandise | $5,156.50 | $8,207.51 | $11,383.03 |
| Women's merchandise | −$85.08 | $2,666.59 | $5,488.52 |

The women's example could miss break-even even though its purchase interval clears the original study benchmark. The calculation assumes that historical purchase lift carries over and that every additional purchaser contributes the same amount. It omits uncertainty in response, costs and margins in the new audience. It also misses possible changes to spending by people who would have bought anyway. Actual profit and ROI remain unknown.

The simulator rejects blank, negative or out-of-range entries and hides stale results. The cost fields stay in page memory. The URL can encode language, section, units, a threshold or a planning choice. Reloading resets the three financial inputs to the example.

## What to measure next

Randomize once per stable customer ID within urbanicity strata, with two email arms and a shared no-email holdout. Record assignment, delivery, overlapping campaigns and the full 14-day outcome window. Define purchase lift, incremental net contribution per assignment and unsubscribe limits before launch. Measure contribution in every arm, including zero purchases, using actual variable and campaign costs. Set a return window and wait for the planned follow-up.

Use **Design** to explore the historical audit's [sample-size grid](../history/audit/reports/scenario_required_n.csv), [power](../history/audit/reports/scenario_power.csv) and [minimum detectable effects](../history/audit/reports/scenario_mde.csv). At a 1% assumed baseline, +0.10 pp true lift and 80% target power per comparison, the normal approximation gives about 197,509 per arm, or 592,527 in total. At the historical sizes, power for that small hypothetical lift is about 11% per comparison.

Those tables address detecting a difference **from zero**. To require a lower bound above a positive business threshold, specify a plausible lift beyond that threshold and size the new study for the gap. Check precision for contribution and unsubscribe guardrails separately. Freeze enrollment and stopping rules before assignment. Prespecify and power any direct campaign contrast or regional interaction before acting on it.

## Check the implementation

Run from the repository root. The first three commands use only the Python standard library. The last command needs an existing Node.js runtime with the built-in test runner. No package installation is required for these checks.

```sh
python -B scripts/build_preview.py --check
python -B scripts/plot_effects.py --check
python -B -m unittest discover -s tests -p test_preview_data.py
node --test tests/preview_metrics.test.cjs
```

[The builder](../scripts/build_preview.py) verifies the hashes of 11 inputs against the [reference revision](https://github.com/yingluokongcheng/hillstrom-email-incrementality/tree/34eb994c94c7de8988ea863c81cf529a13f7457f), checks the CSV exports against the original JSON and reconciles counts and planning grids. It emits only selected aggregate fields. Without `--check` it can create a missing snapshot. It refuses to replace a different file. Inspect any discrepancy before rebuilding in a clean copy.

[The calculations](../preview/metrics.js) use only the original estimates and the selected scenarios. [Python tests](../tests/test_preview_data.py) check export integrity. [JavaScript tests](../tests/preview_metrics.test.cjs) check both financial cards, break-even, endpoint equality, invalid inputs and all 18 planning combinations against the saved tables. The separate [offline reproduction](REPRODUCIBILITY.md) validates the historical analysis in a new directory.
