# Research data admission repair plan

> **For agentic workers:** Use superpowers:subagent-driven-development for owner implementation and separate consumer integration; coordinator owns Git operations. Follow TDD and preserve original data.

**Goal:** Prevent structural or partition-extent checks from granting historical research eligibility when date coverage or security lifetimes remain unresolved.

**Architecture:** The market-data owner issues bounded, hash-bound, explicitly scoped admission artifacts. Existing structural validation stays distinct. Consumers validate artifact identity, dates and eligibility before materializing formal research inputs; exploratory use requires explicit opt-in and retained negative qualifications.

**Tech Stack:** Existing Python/pandas/PyArrow/YAML owner dependencies and standard-library artifact validation.

**Spec:** User-authorized correction of stored-coverage anomalies and historical-universe research admission; existing stored extent and historical alias contracts remain authoritative.

## Global constraints

- No supplier requests, historical strategy reruns, messages, failure resets, automatic deletion or production release cleanup.
- Preserve current/raw data and research results. Any repaired candidate is separately owned, immutable and retains row-level changes.
- Extent identity is not calendar completeness; missing expected dates with no accepted empty-response proof cannot pass.
- Known historical code validity intervals preserve legitimate historical codes; code mapping alone never certifies economic listing lifetime or historical PIT.
- Unresolved/failing evidence cannot grant formal eligibility. Missing receipt, stale hashes, wrong scope and unsupported schema fail closed.
- Public changes contain no private strategy parameters, host paths, credentials or real data. Cross-repository provider merges precede consumer adoption.

## Review focus

- 207 valid old-code rows must remain valid while six expired-alias rows are caught.
- BSE code conversion evidence does not resolve historical listing dates.
- A current stock master does not establish point-in-time availability for an old rebalance.
- The current asset descriptor can be stale while its actual manifest extent is valid; never overwrite request provenance to hide this.
- Tampered inputs after assessment, malformed dates, duplicate mappings and narrowed assessment scopes must not be accepted by a consumer.

### Task1: Owner historical universe admission

Files: new focused universe-admission module(s), existing universe CLI/parser, tests, operations/contracts documentation.
Interfaces: issue a versioned JSON receipt with schema_version=marketdata.universe-admission.v1; admission_status verified/conflict/unresolved, formal_eligible bool, historical_pit_status passed/unknown/failed, scope start_date/end_date, bindings universe_sha256/instruments_sha256/owner_revision/mapping identity, deterministic count categories and bounded examples. Public function accepts explicit universe/instruments/scope and output/optional row-detail paths; never mutates source. Actual current-master-only historical receipts have historical_pit_status unknown and formal_eligible=false. Preserve existing structural validator API separately.
- [ ] Write/run failing tests for post-delist selection, expired/valid old aliases, unknown security, unresolved prelisting BSE, malformed/ambiguous mapping, scope boundaries and input mutation.
- [ ] Implement bounded chunked CSV audit and explicit lifecycle classifications using existing historical alias sources. No blanket removal of unresolved rows.
- [ ] Expose read-only CLI and docs; verify CLI JSON exit semantics, source identity and independent no-provider execution.

### Task2: Owner sparse asset coverage admission

Files: focused scoped partition/date coverage module, existing contract CLI/parser, tests and contracts/operations docs.
Interfaces: marketdata.asset-research-admission.v1 receipt; asset key, explicit scope, manifest/physical inventory/calendar bindings, extent status separate from expected-session coverage, missing/invalid/accepted-empty counts and bounded examples, formal_eligible false for unresolved gaps. Reuse existing extent API; bounded double inventory capture rejects drift. New positive empty evidence must be hash/scope-bound owner evidence; if no supported source contract exists, remain unknown rather than accept caller assertions.
- [ ] Write/run failing tests distinguishing exact extent from missing sessions, mismatched dates, stale manifest, out-of-range assessments and malformed empty assertions.
- [ ] Add fixed read-only contract CLI (no provider requests); issue receipts with explicit source/count/limits and preserve ingestion query provenance.
- [ ] Exercise real three-asset evidence only after merged immutable installation; coordinated metadata refresh updates only stale descriptors under owner publication lock.

### Task3: Research consumer boundary

Owned in a separate quant-research task worktree/PR. Consume the owner JSON schema without sibling imports. At the direct universe CSV input, check exact input hash and complete requested scope before default formal use. Explicit exploratory opt-in records blocked/unverified qualification and never production eligibility. Bind negative source eligibility into hotspot source gates without hiding it behind retained physical rows or upgrading arbitrary frames into verified source completeness.
- [ ] Write/run failing receipt-missing/tampered/wrong-scope/conflict tests and legacy-exploration explicit-opt-in tests.
- [ ] Preserve existing outputs; do not automatically rerun strategies or change production research aliases. Verify relevant existing composition/hotspot suites and applicable research static/doc gates with recorded dependency identities.
- [ ] Merge provider before consumer and record tested provider/consumer revisions. Missing installed capabilities must fail closed, not invoke a retired source checkout.

### Task4: Retained real-data acceptance and closeout

- [ ] Verify all three actual manifests/inventories and current descriptor differences; investigate dated empty-response evidence before claiming real data loss.
- [ ] In a new retained candidate remove only 133 current-master post-delist conflicts and six expired aliases, retaining139-row diff and unresolved BSE qualification; do not publish over the original universe.
- [ ] Validate original and candidate through the new owner gate, demonstrate formal refusal on unresolved evidence and successful explicitly downgraded exploratory inspection without running a strategy.
- [ ] Run required full owner quality gate and public required CI; validate consumer affected suites and independent review. Merge normally; install only stable merged release if needed. Preserve data and all prior production generations. Retire only task-owned caches/envs/worktrees after no live dependencies and retain exact source/lock/reproduction evidence.
