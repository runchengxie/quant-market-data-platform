# Research data admission

[简体中文](research-data-admission.zh-CN.md)

Use scoped owner receipts before treating historical universes or sparse raw assets as research inputs. Structural validation and stored extent remain separate checks. Neither proves historical point-in-time availability.

## Historical universes

```bash
marketdata tushare assess-universe-admission \
  --by-date-file /data/universe.csv --instruments-file /data/instruments.parquet \
  --start-date 20240101 --end-date 20241231 \
  --out /data/assessment/universe.json --details-out /data/assessment/universe-rows.csv
```

This local-only command reads the full CSV with a default five-million-row budget and counts rows within the inclusive requested scope. It validates actual dates and securities, uses the owner's existing historical-code intervals, and binds the exact input bytes and mapping identity. Known historical aliases remain valid within their intervals; expired aliases and post-delist rows are conflicts. Unknown securities, missing listing dates and prelisting records remain unresolved. BSE code mappings do not establish economic listing dates or market membership.

The JSON schema is `marketdata.universe-admission.v1`:

- `scope.start_date` and `scope.end_date` use ISO `YYYY-MM-DD`; inputs also accept `YYYYMMDD`.
- `bindings` contains `universe_sha256`, `instruments_sha256`, `mapping_sha256`, `owner_revision` and `source_dirty`.
- `admission_status` is `verified`, `conflict` or `unresolved`, covering the interval checks only.
- `historical_pit_status` is `unknown` and `formal_eligible` is `false`: a current instrument master never certifies historical PIT.
- `counts`, `by_date` and bounded `examples` retain categories; `reasons` explains negative qualifications. Optional CSV details include every scoped row.

The existing `validate-a-share-universe` API and CLI retain their structural behavior. Building a candidate with `build-a-share-universe --instruments-file ...` opts into removal of explicit snapshot conflicts before liquidity ranking. Unresolved rows remain present and the build's `snapshot_admission` summary retains their count and `formal_eligible=false`. This option does not publish a certified historical universe or infer delisting from absence of same-day trades. Omit it to preserve legacy building behavior.

## Sparse trade-date assets

```bash
marketdata contract assess-research-admission \
  --current-contract /data/metadata/current_assets/a_share_current.json \
  --asset moneyflow --calendar-file /data/core_calendar.parquet \
  --start-date 20240101 --end-date 20241231 \
  --out /data/assessment/moneyflow.json
```

Supply an owner core calendar as CSV or Parquet with `cal_date` and `is_open` (`0` or `1`); an optional `exchange` column is filtered to `SSE`. The calendar must contain each calendar date in the requested scope, including closed days. Duplicate dates, invalid dates, missing calendar days and scopes without open sessions are rejected. Calendar inputs are limited to 16 MiB and 100,000 rows. Parquet schema and row counts are checked before reading; only required calendar and lifecycle columns are loaded, excluding unrelated columns. The assessment checks trade-date partition layout, nonempty Parquet contents and every stored `trade_date` value in scope. Use `--max-files` and `--max-rows` to declare larger budgets; the CLI defaults are 20,000 files and five million scoped rows. Calendar and instrument tables have fixed safety limits; no provider calls occur.

The schema is `marketdata.asset-research-admission.v1`. `bindings` contains the captured contract and raw manifest SHA-256, physical inventory SHA-256, calendar SHA-256 and owner source identity. `extent_status` (`verified`, `unknown`, `invalid`) reports the existing stored-extent proof independently. `stored_coverage_status` and its `coverage_status` synonym (`passed`, `unknown`, `failed`) describe expected session coverage. Counts and bounded examples report missing/invalid dates and accepted empty dates.

Missing expected sessions remain `unknown`; invalid partition contents are `failed`. No supported hash-bound owner empty-response contract exists for these assets, so `accepted_empty_dates` remains zero. Manifest `empty_dates`, arbitrary lists and incremental request dates cannot prove an intentionally empty session. The assessment never rewrites ingestion query provenance or current descriptors.

`formal_eligible=true` is possible only for the explicitly declared `eligibility_scope=partition_date_coverage`, with complete session/date evidence, verified extent and a known immutable owner revision. It does not certify per-security row completeness, historical PIT, or an arbitrary downstream DataFrame. `historical_pit_status` stays `unknown`. Consumers must match the scope and current input bindings and assess other required dimensions separately.

## Identity, output and exit behavior

Both commands print JSON and return zero only when `formal_eligible` is true; unresolved or conflicting receipts return one. Invalid inputs fail with a nonzero exit and cannot issue a positive receipt. `--out` and `--details-out` create new files exclusively and refuse overwriting any existing file, including sources. Parents are created as needed. `--max-examples` accepts 0–100 (default 10).

Inputs and publication metadata are rechecked after assessment; observed changes abort it. Inventory identity hashes paths, sizes and modification times and uses two scans; it is not a cryptographic content audit or a filesystem transaction, and it cannot exclude ABA changes. A dirty source checkout reports `owner_revision=null, source_dirty=true`; downstream formal consumers must refuse it. Installed VCS metadata or a versioned release installation supplies the immutable revision. Receipts describe assessed bytes and do not lock later readers; consumers must revalidate them before use.
