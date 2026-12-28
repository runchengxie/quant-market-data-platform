# `current_assets` migration status

[中文页面](current-assets-migration-status.md)

Original record dated 2026-09-18.

## Contract review on 2026-12-28

In `metadata/current_assets/a_share_current.json`, `hsgt_top10`, `margin`, `margin_detail` and `ths_member` are `available` with completed, nonempty manifests. The first three have `as_of` 20261218, which does not establish the last trading date. For `ths_member`, `as_of` is 20261002 and `stored_coverage.status` remains `unknown`. Check membership, missing dates and availability time for the target day. The September record alone warrants no republication.

`tests/test_tushare_output_safety.py` covers partition resume and `tests/test_current_publication.py` covers stale versions and registry retries. Neither establishes vendor coverage. Check asset dates separately from service exits in the [operations overview](../operations/data-status.en.md). The sections below preserve September decisions.

## Completed

- Confirmed staging candidates were archived under `archive/staging/`.
- Multiple data batches were published from dated physical directories into the current contract.
- Valid versions were added for `hsgt_top10`, `margin`, and `margin_detail`.
- The `moneyflow_hsgt` manifest was corrected.
- `moneyflow_ths` was revalidated and published as the 20260908 version.
- General research data, THS hot stocks, and the DC-concept candidate universe use the current contract.
- The DC-concept reader fails when the current contract is missing.
- An evening report was republished once using the new data directory.

## Deferred

`ths_member` remains deferred because `manifest.yml` is missing and the TuShare endpoint is rate-limited.

## Closeout findings

- Reads of `latest` were audited across deployment, research, publication, and recovery flows.
- Publication-failure and rollback paths have dedicated fixtures, no-send checks, and tests.
- Minute materialization, context building, publication, and recovery still use `latest`; keep it under the production contract instead of deleting it.
- `ths_member` remains blocked by the live TuShare source and rate limits. Do not publish it before the recovery conditions are met.

## Relationship to repository migration

The remaining work described here concerns cleanup of the current-assets compatibility layer inside the data platform. Migration of the old repository's capabilities is complete. Readable copies of the old repository and historical notes are under `quant-market-data-platform/docs/migration/legacy-materials/` or `quant-research/docs/migration/legacy-materials/`. The `latest`, rollback fixture, compatibility-link, and `ths_member` items here concern data-production contract governance. The audit has recorded decisions; do not remove or publish these items without no-send, rollback, and recovery validation.

## Decision at closeout

No compatibility links were removed in this review. They still serve publication, recovery, minute materialization, or context-building flows, and removing them directly would increase production risk.

Before a future removal, first switch the corresponding reader and pass no-send, rollback, and recovery checks.
