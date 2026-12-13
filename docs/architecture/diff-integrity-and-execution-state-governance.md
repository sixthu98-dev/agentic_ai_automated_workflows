# Diff Integrity and Execution-State Governance

**Document type:** Architecture governance / engineering verification guide  
**Status:** Proposed — draft for review  
**Applies to:** Documentation, configuration, policy, model manifests, runtime packages and code changes  
**Related ADR:** [Distributed Intelligence Architecture: On-Device, Edge, Cloud and Hybrid Inference](on-device-edge-cloud-inference-governance.md)  
**Related specification:** [Physical AI and Edge AI — System Architecture Specification](physical-ai-edge-ai-architecture-specification.md)

## 1. Purpose

This guide defines how to prove that a declared change is the same change that exists in a Git branch, was committed, was tested and—only when separately authorized—exists in a target runtime.

It addresses a common evidence failure: correct-looking text is presented as proof of a state change even though the actual patch, worktree, commit, CI run or deployed state has not been verified.

## 2. Core distinction

| Evidence layer | What it proves | What it does not prove |
|---|---|---|
| Declared content | Intended configuration or documentation text exists in a source artifact | That the file is applied, committed or active |
| Unified diff | A reviewable delta exists between two Git states | That a branch was committed or CI passed |
| Worktree / branch | The working tree or branch contains the change | That the commit was pushed or accepted |
| Commit / tree / blob | Git records the exact content and parent relationship | That CI or a target runtime used it |
| Pull request comparison | The feature branch delta against a named base | That the PR is merged or deployed |
| CI evidence | Stated checks ran for a source SHA and produced recorded results | That production deployment or physical behavior is safe |
| Runtime / environment evidence | A named target reports a verified runtime/configuration state | That all other targets have the same state |

These layers are complementary and must not be substituted for one another.

## 3. Valid diff requirements

A reviewable patch should identify:

- the repository and comparison base/head;
- the exact changed path;
- the change status: added, modified, renamed or deleted;
- the old and new content identity where applicable;
- one or more content hunks showing the actual delta;
- a summary consistent with the patch and changed-file list.

For an existing file, the patch should identify the previous and resulting content. A valid change may contain additions only, deletions only, or both; the presence of both plus and minus lines is not mandatory.

For a newly added file, Git may use an all-zero old blob identifier because there was no previous file. The patch must still show the new file identity and the added content hunk. An all-zero old identifier by itself is not evidence of an applied change. Both blob identifiers being all zero, or a response with no usable hunk/content, is insufficient to prove a real patch.

An empty diff, an all-zero placeholder, a file snapshot without a base comparison, or a text excerpt without Git metadata must not be reported as a verified patch.

## 4. Repository verification sequence

Use the following sequence for every governed documentation or implementation change:

1. **Audit the base.** Record repository, default branch, feature branch, base commit and current feature-branch head.
2. **Inspect the worktree.** Record staged, unstaged and untracked paths. Confirm no unrelated changes are included.
3. **Validate the patch.** Inspect changed paths, actual hunks, whitespace errors and file status. Confirm the diff summary matches the file list.
4. **Review the content.** Validate architecture invariants, path references, terminology, acceptance criteria and scope.
5. **Commit on the feature branch.** Record the commit SHA and parent SHA. Do not write directly to the default branch.
6. **Verify the remote branch.** Fetch the file from the exact branch and compare the returned content/blob identity with the intended artifact.
7. **Compare base and head.** Confirm ahead/behind counts and inspect the complete changed-file list. A documentation-only change must not silently include runtime or workflow edits.
8. **Verify the pull request.** Confirm exact base branch, head branch, head SHA, changed paths and draft/review status.
9. **Verify CI when applicable.** Bind workflow run, test results and evidence artifacts to the exact source SHA and run attempt.
10. **Verify runtime state only when separately authorized.** Identify the environment, deployment identity, artifact digest, configuration version, observation time and independent verifier.

Do not skip from step 1 to step 8 by treating a generated patch or file body as proof of a commit.

## 5. CI and runtime evidence binding

A CI result is valid only for the source and target actually tested. Evidence should include:

- repository full name and source ref;
- base SHA and tested head/source SHA;
- changed-file list or patch digest;
- workflow run ID and attempt;
- workflow/job/check names and result;
- test target, environment and relevant tool/runtime versions;
- artifact names, retention and SHA-256 digests;
- verification timestamp and verifier identity.

A green workflow on a different commit is not evidence for the reviewed head. An artifact without source-SHA binding is incomplete evidence.

Runtime or deployment evidence is a separate record. It must identify the target environment, deployed artifact/model/configuration digest, policy version, observed state, verification method and independent verifier. Do not infer runtime activation from a commit, pull request, CI success or deployment request.

## 6. Physical AI and Edge AI integrity implications

The same evidence distinction applies to Physical AI systems:

- A policy file containing the correct actuator limit does not prove the device loaded that policy.
- A model manifest containing an expected digest does not prove the installed model bytes match that digest.
- A Git commit does not prove the target device activated that model or policy.
- A successful model inference does not prove an actuator accepted or executed a command.
- An application log saying “success” does not independently prove physical outcome.

For governed physical action, verify both the software decision path and the enforcement boundary. Negative tests must demonstrate that denied, expired, malformed, replayed, wrong-scope or unverifiable requests produce no actuator command. Positive tests must independently observe the expected, bounded outcome.

## 7. Evidence and state model

Keep evidence records distinct from declared facts and operational state.

Recommended evidence envelope:

| Field | Meaning |
|---|---|
| repository | Canonical repository full name |
| base_ref / base_sha | Comparison target and exact base commit |
| head_ref / head_sha | Feature branch and exact commit under review |
| changed_paths | Exact changed paths and statuses |
| patch_digest | SHA-256 of the canonical patch representation |
| commit_sha / parent_sha | Git commit identity and parent |
| ci_run_id / attempt | Exact workflow execution |
| test_target | Unit, contract, integration, security or runtime target |
| artifact_digests | SHA-256 values for retained evidence artifacts |
| environment_id | Target environment, when deployment verification is authorized |
| policy_version / model_digest | Runtime policy and model identity, where relevant |
| verification_status | PENDING, VERIFIED, REJECTED or EXPIRED |
| trace_id | Correlation identifier across decision, execution and audit events |

The envelope is an evidence record, not a source of authorization by itself. IPL and the relevant governance boundary determine whether the evidence is sufficient for the requested decision.

## 8. Fail-closed rules

Reject or leave the verification gate pending when:

- the base or head SHA is unknown;
- the patch is absent, malformed or inconsistent with the changed-file list;
- the branch contains unrelated or unauthorized changes;
- the remote file does not match the reviewed artifact;
- the PR targets an unexpected base or points to a different head;
- required CI checks are missing, failed or bound to another commit;
- an evidence artifact is missing, expired, unverifiable or not bound to the source SHA;
- runtime identity, policy, model digest or target environment cannot be validated.

Unknown is not success. Missing evidence must not be converted into an inferred PASS.

## 9. Documentation-only change boundary

For documentation-only work:

- limit the branch to the documented Markdown/ADR files;
- do not claim runtime tests were run unless they actually were;
- use Markdown/link/reference checks where available;
- verify the exact feature-branch files and the base/head comparison;
- record CI status accurately, including “not run” where appropriate;
- do not infer runtime deployment or production authorization.

The current documentation task does not authorize runtime code, CI workflow, secrets, credentials, infrastructure, model, network, device or actuator changes.

## 10. Required review checklist

- [ ] Base and head commits recorded.
- [ ] Feature branch, not default branch, contains the changes.
- [ ] Changed-file list matches the patch.
- [ ] Diff hunks contain the actual content delta.
- [ ] Added-file blob/hunk semantics are correctly interpreted.
- [ ] No unrelated or prohibited path was modified.
- [ ] Markdown links and architecture references resolve.
- [ ] CI evidence, if required, is bound to the exact head SHA.
- [ ] Runtime or deployment claims have independent target evidence.
- [ ] No authorization is inferred from documentation, commit or CI status alone.

## References

- [Git documentation — git-diff](https://git-scm.com/docs/git-diff)
- [Git documentation — git-show](https://git-scm.com/docs/git-show)
- [Physical AI and Edge AI — System Architecture Specification](physical-ai-edge-ai-architecture-specification.md)
- [Distributed Intelligence Architecture ADR](on-device-edge-cloud-inference-governance.md)
