# Read-only fundamentals audit API

[简体中文](fundamentals-audit.zh-CN.md)

Import `quant_market_data_platform.fundamentals_audit` to inspect retained assets
without binding downstream code to provider split modules. Install the locked
`research-features` extra for pandas and Parquet readers. No credentials or provider
requests are needed. These calls do not publish assets or change current pointers.

| Public function | Contract |
| --- | --- |
| `read_verified_raw_bundle(asset_dir)` | Return `(metadata, completeness, observation, frames)` only after existing immutable raw-v2 completeness, seal, content and retrieval checks pass. |
| `select_fundamental_revisions(dataset, frame)` | Return `(selected_frame, superseded_update_count, superseded_announcement_count)`. Use owner identity, update precedence and ambiguity checks, collapse identical duplicates, preserve latest missing values and leave the input unchanged. |
| `read_statement_observation(entry, manifest, available_delay_days=1)` | Verify hash, rows and timezone-aware retrieval time. Visibility is the later disclosure/Shanghai observation date plus a positive integer number of calendar days (bool/fractional values fail). |
| `normalize_symbol(value)` | Apply the owner's TuShare identifier normalization. |
| `asset_integrity_checks(asset_dir, integrity)` | Return individual content-integrity checks, including aggregate hash and safe receipt paths. |
| `manifest_seal_checks(asset_dir)` | Return individual manifest/seal checks. |
| `resolve_manifest_control_path(root, value)` | Resolve optional relative or retained absolute control paths; missing values return `None`. This is not a sandbox or containment check. |

Revision selection requires the caller's normalized `symbol` column and every
dataset primary identity column (for statements: `end_date`, `report_type`;
for indicators: `end_date`, `ann_date`). Missing, null or blank primary identities
fail before ranking. Optional deduplication dimensions such as statement
`f_ann_date` keep missingness for downstream diagnostics; absent optional columns
are not invented or filled. Optional company
type and retrieval columns retain their owner-defined identity meaning. It does not
apply strategy filters, fill null values, annualize ratios, establish units or claim
historical revision completeness. Research retains these decisions and evidence.

`FieldValidationError` and `PitProvenanceError` are exported from this facade so
callers can handle owner validation failures without importing internal modules.
Other malformed/missing input errors propagate. Consumers must inspect every check
rather than interpreting the existence of a receipt as a passing result.

The statement-part reader validates one part, not the surrounding raw bundle. For
raw-bundle admission call `read_verified_raw_bundle` first. A source change during a
long audit still requires a caller-owned end-of-run input identity check.

Synthetic contract tests: `pytest tests/test_fundamentals_audit.py
 tests/test_statement_versions.py tests/test_tushare_a_share_fundamentals.py`.
These fixtures do not establish provider coverage or live production readiness.
