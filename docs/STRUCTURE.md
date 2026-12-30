# Project structure and code guide

```text
hillstrom-email-incrementality/
├── README.md                     # English homepage
├── README.zh-CN.md               # Chinese explanation
├── requirements.txt             # Frozen Python dependencies
├── Run_analysis.cmd             # Windows convenience launcher
├── config/                      # Original plan + execution settings
├── data/raw/source_manifest.json # Source URL and expected hashes
├── docs/                        # Design, provenance, freeze, history
├── preview/                     # Bilingual interactive case and aggregate snapshot
├── docs/PREVIEW.md              # Decision walkthrough and local checks
├── docs/images/                 # Screenshots of the interactive case
├── scripts/                     # Download, analysis, report, verification
├── docs/effects.svg             # Overall and regional intervals
├── tests/test_preview_data.py    # Snapshot integrity and original planning grids
├── tests/preview_metrics.test.cjs # Threshold, economics and planning checks
├── tests/test_effect_plot.py    # Counts, units and interval checks
├── tests/test_reproduction.py   # Isolation, output completeness and assigned counts
├── tests/test_input_guards.py   # Conflicting caches and incomplete offline runs
├── tests/test_inference.py       # Eight numerical/statistical tests
├── reports/                     # All results, HTML, screenshots, checks
└── history/
    ├── audit/                   # Original audit snapshot
    └── effects-v1/              # Replaced original presentation/utility files
```

| File | Responsibility |
|---|---|
| `scripts/download_data.py` | Fetch or reuse the exact hash-verified source; restore both analysis and audit caches and the row-level audit extract. |
| `scripts/analyze.py` | Validate frozen settings; estimate primary effects, all six regional effects, visits and bootstrap mean-spend uncertainty. |
| `scripts/plot_effects.py` | Regenerate or check the README figure from saved results using only the standard library. |
| `scripts/build_preview.py` | Reconcile 11 frozen inputs and check or create the aggregate snapshot. |
| `preview/index.html`, `styles.css`, `app.js` | Render five sections, localize the case and keep all six regional results visible. |
| `preview/metrics.js` | Compare fixed intervals with a threshold, model conditional net contribution and look up planning scenarios. |
| `preview/data/aggregates.js` | Supply the selected summary statistics in the browser without customer records. |
| `scripts/build_report.py` | Render the static Chinese HTML report from result tables. |
| `scripts/run_offline.py` | Run analysis and reporting with Python socket/DNS calls disabled. |
| `scripts/verify_reproduction.py` | Run tests, reproduce in a new folder, compare seven outputs, recount assigned rows and events, check ten intervals against independent equations and verify the audit snapshot. |
| `tests/test_inference.py` | Synthetic checks, sparse-cell behavior, null symmetry and an independent corrected polynomial reference. |

Start with [study and results](STUDY.md), then read the scientific execution record in [EXECUTION_SCOPE.md](EXECUTION_SCOPE.md). Historical audit scripts retain their original context; use the current root reproduction entry points for a standalone checkout.
