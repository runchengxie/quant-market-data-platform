# Offline index-series declarations

[简体中文](index-series-semantics.zh-CN.md)

`assess_index_series_semantics` checks explicit declarations and file identities. It
never certifies methodology truth, historical availability or a total-return calculation.
Phase one always returns `sc021_eligible=false`. No CLI, provider calls or publication
are added.

```python
from pathlib import Path
from quant_market_data_platform.index_series_semantics import assess_index_series_semantics

receipt = assess_index_series_semantics(
    current_contract=Path("/data/metadata/current_assets/a_share_current.json"),
    asset_key="index_series",
    declaration_file=Path("/data/research-evidence/declaration.json"),
    evidence_roots=[Path("/data/research-evidence")],
    required_kind="gross_total_return",
)
```

The asset must already be published and be one regular file, at most 64 MiB. Metadata
identity uses `PublishedAssetContract`; the actual asset SHA is bound to the declaration
and checked against a manifest SHA when present. Existing date-coverage admission is
unchanged and is not invoked. Coverage, membership, availability and revision statuses
remain separately `unknown`, even when evidence files exist.

A declaration uses `schema_version=marketdata.index-series-declaration.v1`, an exact
`asset_sha256`, and nonempty `series_id`, `index_code`, `currency`, `unit` and `series_kind`.
Kinds are `price`, `gross_total_return`, `net_total_return`, `constituent_weights`.
`methodology_version` and methodology/calendar evidence are required for a complete
*declaration*. Total-return declarations additionally name `dividend_basis`, `tax_basis`
and `reinvestment`. Missing semantic details produce `unresolved`, never default values.
A required-kind mismatch or known weight asset declared as total return is `conflict`.
Asset key or manifest dataset `index_weight`/`index_weight_daily` identifies known weights.
A new dataset's declared kind is still not independently authenticated.

`evidence` maps `methodology`, `calendar`, and optionally `membership`, `availability`,
`revision` to objects containing exactly `path` and lowercase `sha256`. Relative paths
resolve beside the declaration. Absolute paths are allowed only inside an explicit
allowed root after realpath resolution. The declaration itself must be inside those
roots (at most 1 MiB); each evidence file is at most 4 MiB. Missing files, incorrect
hashes and symlink/path escapes are rejected. Unknown declaration fields, including
caller-asserted coverage/PIT statuses, are rejected. Metadata and input hashes are
rechecked before returning; this is not a filesystem transaction or authenticity proof.

The returned schema is `marketdata.index-series-semantics.v1`. `semantic_status` means
`declared`, `unresolved` or `conflict`; `declared` does not mean verified.
`evidence_status=hash_verified_not_authenticated` applies only to referenced bytes.
Bindings include asset, declaration, contract, manifest and owner source identities.
The library returns a receipt in memory and does not write files. Receipts can contain
private paths: store them in the caller's private data directory, not a public repository.
Keep provider/methodology permission, real data admission and research benchmark approval
as independent gates. Index weights and price indices must not substitute for total returns.
