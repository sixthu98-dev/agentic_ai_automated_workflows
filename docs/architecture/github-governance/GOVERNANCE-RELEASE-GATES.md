# Governance Release Gates

**Status:** ACTIVE — fail-closed  
**Applies to:** Gate 1 specification consolidation follow-up PR stacked on PR #6  
**Recorded:** 2026-12-11

## Binding decision rule

    IF (
        Specification_Review == PASS
        AND Dependency_Validation == PASS
        AND Documentation_CI_Evidence == PASS
    )
    THEN
        Specification_Acceptance = ELIGIBLE
        Runtime_Implementation_Acceptance = NOT_GRANTED
        Merge = REQUIRES_SEPARATE_AUTHORIZATION
    ELSE
        Specification_Acceptance = DENIED
        Runtime_Implementation_Acceptance = DENIED
        Merge = DENIED
    END IF

## Required gates

1. **Specification Review** — verify canonical G1-M01..G1-M04 mapping, G1-C01 shared control, policy ownership, reason-code consistency and requirement-to-test traceability.
2. **Dependency Validation** — verify this follow-up branch is based on the current PR #6 feature-branch head and remains stacked. Do not target main while the dependency chain is open.
3. **Documentation CI Evidence** — verify document consistency, clean Markdown tables, branch-bound commit identity and available CI evidence. Gate 1 runtime JUnit remains NOT_RUN until implementation tests are added.

A gate is PASS only when its required evidence has been inspected and accepted. Missing, stale, incomplete, or unverified evidence is not PASS.

## Non-negotiable constraints

- Keep the specification-consolidation follow-up PR in Draft state until review and documentation evidence gates are satisfied.
- Preserve the dependency on PR #6's feature branch; do not retarget to main before PR #4 → PR #5 → PR #6 have been independently reviewed and integrated.
- Do not make direct changes to main.
- Do not claim Gate 1 runtime CI PASS from generic repository regression jobs.
- Treat unknown or unavailable gate state as UNKNOWN, and enforce UNKNOWN != PASS.
- Specification acceptance, runtime implementation acceptance, and merge authorization are separate decisions.
- Even when specification review and documentation CI pass, runtime implementation remains unauthorized until a separate acceptance decision is recorded.

## Dependency snapshot (2026-12-11)

| PR | State | Dependency role |
|---|---|---|
| PR #4 | Open / Draft | Governed CI baseline, base main |
| PR #5 | Open / Draft | Stacked on PR #4 feature branch |
| PR #6 | Open / Draft | Stacked on PR #5 feature branch; current integration target |
| PR #7 | Merged | Integrated into PR #6 feature branch |
| PR #8 | Merged | Integrated into PR #7 / PR #6 feature-branch lineage |

PR #7 and PR #8 being merged does not mean their changes have reached main. The follow-up specification branch is based on the verified PR #6 head commit and targets the PR #6 feature branch.

## State transition policy

- A gate may move to PASS only with a recorded evidence reference, reviewed commit SHA, and reviewer/verification outcome.
- If evidence becomes stale because the relevant head changes, re-evaluate the affected gate; do not carry PASS forward automatically.
- Specification acceptance may become ELIGIBLE only after all documentation gates PASS. ELIGIBLE is not runtime implementation approval.
- Runtime implementation acceptance requires dedicated G1-M01, G1-M02, G1-M03, G1-M04 and G1-C01 tests, exact-commit JUnit/verification artifacts, and independent review.
- Merge requires separate authorization after the applicable acceptance gate; this document does not grant that authorization.

## Scope and limitations

This document records governance policy and release gates. It does not implement runtime identity enforcement, PAT controls, approval execution, Gateway execution, GitHub Enterprise provisioning, or CI jobs for Gate 1 runtime tests.

**Current state:** specification consolidation only. Runtime implementation acceptance is NOT APPROVED, merge authorization is NOT AUTHORIZED, and production activation is NOT AUTHORIZED.
## Specification correction update — 2026-12-11 (version 1.1.0)

The branch adds explicit Fine-grained PAT and Classic PAT policy-state coverage, Organization override rules, public-resource exceptions, verification-timeout fail-closed behavior, Fine-grained PAT approval modes, Classic PAT approval NOT_APPLICABLE behavior, token-type-specific lifetime rules, JSON Schema evidence contracts, row-level test traceability TC-G1-01 through TC-G1-62, and documentation/contract CI.

**Evidence classification:** the Gate 1 suites are deterministic specification-reference tests. They do not establish production Gate 1 runtime behavior or live GitHub Enterprise configuration. Runtime Implementation Acceptance remains NOT APPROVED/BLOCKED. PR remains Draft; merge authorization is separate and NOT AUTHORIZED.
