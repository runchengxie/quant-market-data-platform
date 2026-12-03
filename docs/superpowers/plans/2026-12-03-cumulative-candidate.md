# Cumulative Candidate Implementation Plan

**Goal:** Materialize an isolated cumulative limit dataset candidate without changing current assets.

**Architecture:** A dataclass request pins base and stage manifests and SHA-256 content inventories. Bounded owner validation copies their union into an absent candidate and compares both sources again before returning an owner receipt. No lock claims to exclude unrelated writers.

**Tech Stack:** Python, PyArrow, YAML, pytest.

**Spec:** Owner-approved cumulative publication repair direction; candidate creation is the first increment. Current publication, empty-response acceptance and historical eligibility remain outside scope.

## Constraints and review focus

Only `limit_step` and `limit_cpt_list`; positive nonempty exact-date slices; positive integer file/byte/row budgets. Reject symlinks, overlaps, unexpected files, schema/date mismatches, truncation signals and source drift. Reuse owner cumulative counters and stored extent. Retain run query/statistics and provenance separately. Failed operations remove only their own newly created candidate.

## Task 1: Candidate API and CLI

- [x] Add regression tests for a one-date stage over a three-date base, exact counters, immutable inputs and absent current publication.
- [x] Run tests and observe missing API failure.
- [x] Implement `CandidateLimits`, `CandidateRequest`, `inspect_candidate_source` and `materialize_trade_date_candidate` with bounded content inventories and before/after CAS.
- [x] Extract bounded owner partition totals and reuse them for candidate metadata.
- [x] Add negative tests for malformed dates/schema/empties, symlinks/overlap, budgets, source drift and existing destinations.
- [x] Expose `marketdata contract materialize-trade-date-candidate` with explicit pinned identities and budgets.
- [x] Run targeted tests and format/type checks; root runs full gates and owns Git operations.
- [x] Document command and narrow candidate contract in both operations and contracts language versions.

Validation: 17 candidate tests pass; related stored extent and hotspot mirror tests run with the same existing Python environment. Root owns full quality gates, commit and CI.

Locked task environment validation: 49 focused tests passed, targeted Ruff and ty passed. Disposable test fixtures under `/tmp/mdp-cumulative-focused-owner-20261203` were removed after success; three validation logs remain outside source for root to retain.

Root review hardening: 1 MiB descriptor-safe manifest reads with sanitized YAML errors, bounded directory traversal, admission owner revision identity, and copied-file SHA comparison against prechecked records. ABA copy regression observed failing before repair. Locked task environment: 54 focused tests passed; targeted Ruff and ty passed. Review fixtures removed after success; logs retained under `/tmp/mdp-owner-review-*-20261203.log`.

Strict-budget refactor: isolated entry validation, partition validation, union copy and candidate metadata construction into focused helpers. Complexity ratchet restored to existing 9 C901 / 0 PLR0915; functions over 100 lines restored to 37. Final focused 54 tests, Ruff and ty pass. No debt allowance changes.
