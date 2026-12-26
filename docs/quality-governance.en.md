# Quality governance and maintenance debt

[中文页面](quality-governance.md)

This guide describes local governance commands for Ruff and `ty` coverage, maintainability metrics, compatibility lifecycles, and architecture boundaries. These checks expose existing debt, prevent it from growing, and support gradual tightening.

## Raw L2 quality profiling

The platform provides reusable, read-only structural checks for raw market data. Profile explicit Parquet files without changing them:

```bash
marketdata quality profile \
  --file /path/to/order_2024-12-13.parquet \
  --output /tmp/l2-quality.json
```

For a large tree, use the resumable CPU scanner. It writes one checkpoint update per file and leaves raw Parquet unchanged:

```bash
marketdata quality scan \
  --root /path/to/raw-l2 \
  --checkpoint /tmp/l2-quality.checkpoint.json \
  --output /tmp/l2-quality-summary.json
```

Before materializing a larger derived dataset, run a low-copy pilot on explicit files:

```bash
marketdata quality pilot \
  --file /path/to/deal_2024-12-13.parquet \
  --file /path/to/order_2024-12-13.parquet \
  --file /path/to/snapshot_2024-12-13.parquet \
  --output-dir /tmp/l2-pilot
```

The pilot does not delete or rewrite inputs. `canonical/` contains rows currently safe for a downstream sample; `labels/` contains only `tag` and `exclude` rows with a source row number. Install the optional dependency with `uv sync --extra quality`. Model-input, label, leakage, alpha, and portfolio checks remain in downstream research projects.

Before creating directories or writing, the pilot checks every input Parquet footer and the complete output plan. Inputs must not collide on canonical or labels filenames. Repeated source identities, existing output files (including symlinks or hardlinks), and symlinked output subdirectories are rejected. An existing output directory is allowed only when every planned leaf and manifest is new. Exclusive file creation also refuses a destination that appears after preflight.

Keep inputs stable while the pilot runs. Later I/O failures may leave partial derived files; this is not atomic publication or automatic resume. Inspect that output and select a fresh directory instead of deleting or replacing raw inputs.

Duplicate identities in raw L2 files are scoped by the resolved security and ID columns when a security column is available. For example, `SecuCode=000001, OrderID=7` and `SecuCode=000002, OrderID=7` are distinct. The report records this in `id_scope_columns`.

When order and trade files are both available, check trade references separately:

```bash
marketdata quality integrity \
  --orders /path/to/order_2024-12-13.parquet \
  --trades /path/to/trades_2024-12-13.parquet \
  --output /tmp/l2-integrity.json
```

The reusable opening-auction accounting core is `quant_market_data_platform.quality_opening`. It consumes explicit orders, trades, and cancels, reconstructs remaining bid/ask levels, and reports unknown identities and overdrawn volume. Raw-file discovery, event cutoffs, exchange-specific lag, and snapshot alignment remain downstream because those rules depend on the market and experiment.

## Standard quality gates

```bash
uv run --extra dev python scripts/dev/run_pytest_isolated.py -- -q
uv run --extra dev python -m ruff check .
uv run --extra dev python -m ruff format --check .
uv run --extra dev ty check --error-on-warning
```

The blocking type check is `ty check --error-on-warning`. `[tool.ty.src].include` in `pyproject.toml` combines the former daily and release scopes and additionally protects `symbols.py`.

## Code review and debt visibility

Review for overall code health, compatibility of CLI names and data contracts, correct responsibility boundaries, and focused tests for provider adapters, manifests, CLI arguments, and cross-repository contracts. Avoid growing long functions, oversized files, functions with ten or more arguments, implicit facade exports, and unexplained compatibility layers. Use Google-style docstrings for public entry points and non-obvious helpers; do not reformat or rename the repository for style alone.

Debt visibility commands are non-blocking:

```bash
uv run --extra dev python scripts/dev/quality_debt.py
uv run --extra dev python scripts/dev/quality_debt.py --complexity
uv run --extra dev python scripts/dev/quality_debt.py --json --skip-ruff
uv run --extra dev python scripts/dev/maintainability_metrics.py
uv run --extra dev python scripts/dev/maintainability_metrics.py --markdown
uv run --extra dev python scripts/dev/compatibility_governance.py --check
uv run --extra dev python scripts/dev/architecture_governance.py --check
```

`--complexity` alone reports Ruff rules `C90`, `PLR0911`, `PLR0912`, `PLR0913`, and `PLR0915`. The full local gate also passes `--check-ratchet` to prevent complexity debt from exceeding the accepted baseline. `ty` directly blocks type diagnostics, so there is no separate type-debt inventory.

The public workflows run snapshot-boundary checks, shared quality ratchets, Ruff, pytest, and `pip-audit` on pull requests and `main`. Documentation changes also run strict MkDocs builds and publish Pages from `main`. Pull-request CI is a merge gate. Before a release, run coverage for the affected module.

## Lifecycle capture baseline update (2026-10-02)

The shared ratchet's file/line inventory increased from 456 files / 110,174
lines to 459 files / 110,790 lines for the new reference scanner, independent
input capture module and its behavior tests. Existing long-line, complexity,
function-size and file-size ceilings are unchanged. Acceptance requires the
complete test suite, the unchanged structural budgets and independent review
to pass. Future removal or consolidation of this functionality must lower the
file/line inventory accordingly; this adjustment grants no complexity waiver.

## QuantZone direct connection inventory (2026-10-03)

The explicit CLI proxy option and its restoration tests add 83 Python lines (114,313 to 114,396), with no new files and no changes to complexity, long-line or function/file-size budgets. Removing this option or consolidating its tests must lower the inventory accordingly.

## Explicit research panel inventory (2026-10-16)

The strategy-panel reader and its behavioral regressions add two Python files.
Only the shared file/line inventory is updated to the measured committed surface;
long-line, complexity and function/file-size ceilings remain unchanged. The new
source is fully covered by Ruff and ty, with no new exclusions. Integer date and
duplicate-index regressions, hash validation and asset-kind checks are included.
This accepts feature/test growth, not additional complexity debt. Remove the
corresponding inventory when these modules are consolidated or retired; verify
with the shared ratchet, the isolated full suite and existing governance checks.

## Scoped admission baseline record

The [research admission capability](operations/research-data-admission.md) adds six focused source modules and one synthetic test module. The exact source-total allowance changes 646 to 653 Python files and 150,732 to 151,958 physical Python lines (+7 files, +1,226 lines), with no reserve. Separate modules keep all added functions at or below 100 lines; complexity, argument-count, ignore, typing, coverage and security budgets remain unchanged. The preserved history in `config/code-quality-baseline.json` records the prior allowance. Tighten these totals when the capability or equivalent regression coverage is consolidated or retired; this allowance cannot fund unrelated growth.


The cumulative candidate increment adds exactly four Python files and 849 net physical lines (657 files and 152,807 lines total). It does not increase complexity, oversized-function, argument-count, exclusion or other quality budgets. Tighten this exact allowance when the capability or equivalent regressions are consolidated or retired.

## Dependency audits by environment

Run the shared quality gate with `AUDIT_BASE_SHA=$(git rev-parse origin/main)` on a feature branch.
CI supplies the exact PR base or previous main revision. The gate audits all extras except Qlib
and QuantZone together, then audits the minute environment (TuShare and minute fusion)
independently. It also audits an optional environment if its locked requirements change or
a source, script or test path names that integration. Without a base, only core and minute
are mandatory. Shared modules with no integration name require explicit review.

Before releasing an environment, run the corresponding command at its exact revision.
A failed audit blocks that environment. Use `all` for a mixed installation, including
any minute service sharing an environment with QuantZone. An audit of the minute subset
only applies to an isolated installation matching that export.

```bash
uv run --locked --extra dev bash scripts/dev/audit_dependencies.sh minute
uv run --locked --extra dev bash scripts/dev/audit_dependencies.sh qlib
uv run --locked --extra dev bash scripts/dev/audit_dependencies.sh quantzone
uv run --locked --extra dev bash scripts/dev/audit_dependencies.sh all
```

The optional workflow runs both scans independently on a weekly schedule, on demand,
on version tags and on relevant main changes. Check both results. An unrelated PR can
pass while one or both optional releases are blocked. No advisory IDs are exempted.
