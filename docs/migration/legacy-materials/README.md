# Historical link resolution

The November 2026 structural audit reported 51 missing local link occurrences in this repository, resolving to 28 distinct repository-relative targets. Repeated references are counted separately. This guide supplies source-aware navigation while retaining the legacy snapshot bytes.

Use the immutable source links below when reading an old snapshot. Access to private source repositories requires permission. A source path verified in a Git tree establishes file identity and availability at that revision. It does not establish that a current API or data contract has the same behavior.

## Evidence classes

- `exact-source` links to the original target at the recorded migration source commit.
- `exact-gitlink-source` follows a historical workspace gitlink at its recorded commit, without initializing submodules.
- `historical-root-document` corrects a document-relative reference that was already broken in the archived execution tree. The destination is the matching root document at the same source commit.
- `related-archive-only` offers the same path in a different retained historical snapshot. The original local-only commit is unavailable, so byte or semantic identity is unknown.
- `verified-local-relocation` repairs an editable HK note to its preserved configuration or historical documentation.
- `unresolved` retains an original reference because an exact destination has not been established.

The local-only source commit `0ee6cb70ba022646beb650de995d7fa371a0502f` is recorded as missing in the September re-audit. Related archive links provide historical context, not a reconstruction of that commit.

## Target inventory

Paths in the first column are relative to the listed legacy family root. For HK reading copies, they retain the original link spelling. Counts cover the audit baseline, including links repaired since then.

| Family | Original target | Occurrences | Historical destination | Evidence |
| --- | --- | ---: | --- | --- |
| `quant-market-data-platform-archive` | `docs/operations/credentials.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/credentials.md) | `exact-source` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/integrations.md` | 4 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/integrations.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/testing.md` | 6 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/testing.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/contracts.md` | 4 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/contracts.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/quality-governance.md` | 4 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/quality-governance.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/data-warehouse.md` | 2 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/data-warehouse.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/ownership-migration.md` | 2 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/ownership-migration.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/research-integrity.md` | 2 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/research-integrity.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/compatibility.md` | 2 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/compatibility.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/architecture/quant-repo-boundaries.md` | 3 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/architecture/quant-repo-boundaries.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/documentation-style.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/documentation-style.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/data-lifecycle-architecture.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/data-lifecycle-architecture.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/a-share-research-profile.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/a-share-research-profile.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/a-share-fundamentals.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/a-share-fundamentals.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/concepts/historical-industry-labels.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/concepts/historical-industry-labels.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/a-share-flow-ownership-features.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/a-share-flow-ownership-features.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/a-share-tushare.md` | 3 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/a-share-tushare.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/etf-minutes.md` | 2 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/etf-minutes.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/research-data-interface.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/research-data-interface.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/quota-rendering.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/quota-rendering.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/afml-research-features.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/afml-research-features.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/maintenance-audit.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/maintenance-audit.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/credentials.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/credentials.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/context-data.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/context-data.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/a-share-fund-top10-ownership-features.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/a-share-fund-top10-ownership-features.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/hk-archive-restore.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/hk-archive-restore.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/backup-and-dev.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/backup-and-dev.md) | `related-archive-only` |
| `quant-market-data-platform-local-legacy-20260918` | `docs/operations/package-publishing.md` | 1 | [source](https://github.com/runchengxie/quant-market-data-platform-archive/blob/4a0ea4d705eb1d5efaa4192e5205986372ba922c/docs/operations/package-publishing.md) | `related-archive-only` |

## Provenance and limits

Source revisions follow the historical-materials manifest and repository inventory. Each source target was checked against the complete Git tree at the recorded immutable revision. Historical workspace destinations additionally use the gitlink recorded in the workspace tree. The original local-only data snapshot remains unavailable. Unresolved rows need source history or retained artifact evidence before further correction.
