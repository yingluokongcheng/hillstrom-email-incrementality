# History and preservation

1. **Audit v1:** fixed plan, source metadata, missingness/allocation/balance checks, identical-row diagnostics and prospective scenario power. The [audit inventory](audit_preservation.json) covers 35 files in the checkout plus three files restored only on the local machine. It verifies the distributed copy, including the redacted verification record described below.
2. **Effects v1:** overall primary effects, all regional and secondary results, tests, offline reproduction and report screenshots. The original project remains untouched on the author's machine. Its 70-file hashes are recorded in [effects_preservation.json](effects_preservation.json).
3. **GitHub review package:** English/Chinese documentation and standalone download/verification entry points. The statistical settings, results, frozen inference tests and analysis code are unchanged. The current revision adds separate tests for data restoration, offline execution and reconciliation of group counts. Replaced original READMEs, manifest and local verifier are retained in `history/effects-v1/`. The original manifests are retained as historical records. The [root manifest](../file_manifest.json) covers the current checkout, excluding itself and files restored locally.

## Public copies and original checksums

Three historical JSON files now use a placeholder for the original local directory. This is the only field changed in [audit verification](../history/audit/reports/verification.json), [effect verification](../reports/verification.json) and [packaging verification](../reports/packaging_verification.json). All timestamps, numerical checks and output hashes remain intact. The English and Chinese effects-v1 README links now resolve from their archive folder.

This working copy contains four PNG screenshots with the same decoded RGB pixels as the original JPEGs. The two audit screenshots are covered by the current audit inventory. The audit inventory also reflects the redacted verification file. The [original audit manifest](../history/audit/file_manifest.json), [original effects manifest](../history/effects-v1/file_manifest.json) and [effects preservation record](effects_preservation.json) retain the earlier hashes for provenance. Those historical hashes differ for edited copies. No scientific freeze hash has changed.

## Reading older reports

Publication labels in archived HTML and JSON describe the run at the time it was recorded. Historical README statements such as “no publication” refer to that stage; the review package was subsequently approved for publication as [hillstrom-email-incrementality](https://github.com/yingluokongcheng/hillstrom-email-incrementality). The original local review package is retained unchanged. New verification results are stored separately, never used to replace earlier success/failure history. `.gitattributes` disables Git newline conversion to preserve frozen hashes on checkout.

An original data audit is not independent verification of the source experiment. Likewise, byte-identical reproduction verifies computational consistency, not the truth of causal assumptions or transportability to another business.
