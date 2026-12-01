# Architecture maturity implementation plan

Goal: preserve existing financial-data audit semantics while removing consumer imports
of provider internals. Provide owner-maintained read-only public primitives, then
adopt the merged provider in Research. Keep research calculations private.

Design: a `fundamentals_audit` facade owns verified raw-bundle reading, revision
selection, statement observation clocks, symbol normalization and integrity/control
path inspection. It delegates to the existing financial-data owner; no algorithm is
copied or changed. Readers do not publish, mutate inputs or collect provider data.
Strategy eligibility, annual selection and financial arithmetic stay downstream.

Alternatives: copying normalization into Research duplicates ownership; registering
private imports only hides the regression. A public facade preserves one owner and
lets future internal refactoring retain a tested contract.

- [x] Add public contract tests for tampering, visibility delay, revision precedence,
  missing latest values, identity conflicts and non-mutating reads; observe failure.
- [x] Implement the minimal facade and bilingual contract documentation.
- [x] Update current bilingual architecture boundaries for Engine/Runtime ownership.
- [x] Run the required locked provider quality gate; record actual failures/limits.
- [ ] Review and deliver provider PR before updating the consumer pin.
- [ ] Migrate four Research consumers, register only exact public imports, run the
  import ratchet and affected regressions against the merged provider.
- [ ] Add Research validation receipt invocation using the independent Standards
  tool; bind exact provider/consumer source and locks, preserve failures and skips.

Production boundary: synthetic recovery evidence never proves live readiness.
No service, scheduler, database, shared data pointer or release retirement changes.

Provider validation: complete locked quality gate passed (2,556 tests passed,
one optional Qlib integration skipped; no known dependency vulnerabilities).
Independent review corrections preserve optional disclosure missingness while
rejecting incomplete primary identities and noninteger visibility delays.
