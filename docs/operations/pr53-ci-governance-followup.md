# PR #53 CI Governance Follow-up

- **Status:** Implementation candidate; live ruleset application remains an administrator action.
- **Base commit:** `f52a8f9c9ec98c26c0e0532e720eed522897836c`
- **Scope:** PR-target trigger coverage, explicit commit-identity semantics, fail-closed identity tests, and required-check ruleset specification.
- **Safety boundary:** This branch does not modify `main` and does not claim that a GitHub ruleset has been applied.

## 1. Workflow trigger semantics

The `pull_request.branches` filter is evaluated against the PR **base / target branch**, not the source branch. The governed verification workflow now targets:

- `main`
- `feat/**`
- `fix/**`
- `chore/**`

This closes the trigger gap for pull requests whose destination is a feature, fix, or chore integration branch. GitHub documents this filter behavior in [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

## 2. Required status-check contract

The import candidate is `.github/rulesets/governed-integration-branch-required-checks.json`. It targets feature/fix/chore branches and requires these exact job check contexts:

1. `governed-verification-pipeline`
2. `postgresql-force-rls-integration`
3. `aras-native-runtime-conformance`
4. `full-regression`
5. `verification-evidence-manifest`

The required-check policy is strict: the branch must be current with its base before a merge. The manifest job summarizes upstream evidence and fails closed when required evidence is incomplete.

## 3. Live enforcement status — not yet applied

At audit time (2026-12-15):

- `GET /repos/{owner}/{repo}/rulesets?includes_parents=true` returned an empty list.
- The `feat/ci-evidence-manifest-20261215` branch was reported as `protected: false`, with required-check enforcement `off`.
- `main` was also reported as `protected: false`, with required-check enforcement `off`.

Therefore, the JSON file is an import specification only. It is **not** evidence of an active ruleset. GitHub requires repository administrator access or the repository-rule editing permission to create or edit rulesets; the available GitHub connection in this task exposes ruleset reads but no ruleset mutation operation. An administrator must apply the candidate through repository Settings → Rulesets, then verify the live ruleset by reading the rulesets API and checking the target branch protection state. See [Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository).

Do not mark the branch-governance gate PASS until the live API confirms the active ruleset and the required check contexts.

## 4. Manifest SHA semantics

Manifest schema version `1.1` separates the commit identities:

| Field | Meaning |
|---|---|
| `head_commit_sha` | Source commit that the PR or push run validates |
| `pr_merge_ref_sha` | Synthetic merge-ref checkout SHA for a `pull_request` event; null for other events |
| `base_commit_sha` | PR target branch commit from the event payload; null for non-PR events |
| `actual_merge_commit_sha` | Actual PR merge commit, only when the event payload confirms `merged: true` and supplies a valid merge SHA; otherwise null |

The legacy `commit_sha` field remains as a compatibility alias for `head_commit_sha`. The ambiguous `merge_commit_sha` field is removed. A normal pre-merge PR run must not claim an actual merge commit.

## 5. Fail-closed test coverage

The manifest tests cover:

- Missing, malformed, or non-object `GITHUB_EVENT_PATH` payloads.
- Invalid `head` / `base` object shapes and invalid SHA formats.
- PR and push event identity integration paths.
- Checkout SHA mismatch.
- Artifact workflow-run ID and source-head SHA mismatch.
- Merged PR event without an actual merge SHA.
- JUnit hash, failure, error, and skipped-case semantics.

The mapping `ci/workflow-traceability.yaml` pins the governed workflow's exact Git blob SHA and maps the manifest identity test step to its implementation and test sources. Its refresh is intentionally fail-closed: the mapping must match the workflow blob exactly.

## 6. CI rerun provenance

- Workflow blob SHA: `9007f43cf8a78b580d264472d305fd8fe283e540`
- Mapping blob SHA after refresh: `bf36dc0840864e6dfb973d7ce2eca8a8ecd036d3`
- Mapping source reference: `2acab393f52391d451781eedf699de48f50d1e37`
- Traceability refresh commit: `6895be87fcefc8dd96f03d677037a86a8d7f42c9`

A new push/PR verification run must execute against the refreshed branch head. Earlier failed runs against `2acab393...` remain immutable historical evidence and must not be relabelled as passing.

## 7. Acceptance gates

1. Focused unit tests pass on the PR merge-ref workflow run.
2. Governed verification, PostgreSQL FORCE-RLS, ARAS native conformance, and full regression jobs pass.
3. The verification manifest reports PASS and binds artifacts to the expected source head and run.
4. The live feature-branch ruleset is applied by an authorized administrator and confirmed through the GitHub API.
5. The PR receives review and is merged only after the above required evidence is available.

Until item 4 is verified, required-check governance is **UNVERIFIED**, not PASS.
