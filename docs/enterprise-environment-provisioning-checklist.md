# Enterprise Environment Provisioning Checklist

**Document ID:** IPL-GHE-EMU-CHECKLIST  
**Version:** 1.0.0  
**Source:** IPL-GHE-EMU-RUNBOOK v1.0.0  
**Status:** Planning baseline — not evidence of a provisioned Enterprise  
**Execution policy:** Fail-closed; verify each gate before advancing

## 1. Scope and non-goals

This checklist operationalizes the Enterprise Managed Users (EMU) runbook. It covers Enterprise ownership/hosting, IdP and SCIM, organization/rulesets, PAT/GitHub App/workload identity, Secret Manager, conditional security entitlements, repository migration assessment, IPL/Gateway readiness, CI evidence, and controlled activation.

This checklist does not authorize creation of an Enterprise, IdP/App credentials, live settings changes, source repository migration, production GitHub API writes, or any write to main.

## 2. Environment decision register

| Decision | Required value | Current status |
|---|---|---|
| Hosting target | GitHub.com EMU or GHE.com data residency | PENDING |
| Data-residency requirement | Written requirement / not required | PENDING |
| Enterprise slug | GITHUB_ENTERPRISE_SLUG | PENDING |
| Organization login | GITHUB_ORG_LOGIN | PENDING |
| EMU shortcode | EMU_SHORTCODE | PENDING |
| Setup principal | <EMU_SHORTCODE>_admin | PENDING |
| IdP provider | Entra ID / Okta / PingFederate / verified alternative | PENDING |
| Authentication | Provider-supported SAML or OIDC | PENDING |
| Provisioning | Supported SCIM 2.0 integration | PENDING |
| Secret Manager | Approved provider and workload federation | PENDING |
| API host | Verified GitHub.com or GHE.com API base URL | PENDING |
| Enterprise / organization IDs | Exact immutable IDs | PENDING |
| Source repository | sixthu98-dev/agentic_ai_automated_workflows | PERSONAL SOURCE; NO DIRECT EMU TRANSFER |
| Destination repository | Organization login / agentic_ai_automated_workflows | NOT CREATED |

Enterprise slug and organization login are separate identifiers. Do not infer API host before selecting the hosting target.

## 3. Provisioning gates

### P0 — Ownership, commercial and hosting decisions
- [ ] Name Enterprise/subscription owner.
- [ ] Name Identity administrator and Organization/IdP group owner.
- [ ] Name Security administrator and security contact.
- [ ] Name Legal/open-source policy owner and license exception approver.
- [ ] Name GitHub App owner and Secret Manager/platform administrator.
- [ ] Name IPL/Gateway engineering owner and migration owners.
- [ ] Establish at least two governed recovery/admin paths.
- [ ] Decide GitHub.com versus GHE.com from a documented data-residency requirement.
- [ ] Verify current trial duration, license limit, feature entitlements, and end-of-trial consequences.
- [ ] Record decision, approver, date, and evidence reference.

**Exit evidence:** approved ownership matrix, hosting decision, entitlement assessment, recovery plan.

### P1 — Create and secure EMU Enterprise
- [ ] Authorized owner creates the EMU Enterprise using the selected hosting target.
- [ ] Record Enterprise slug, EMU shortcode, immutable Enterprise ID, and API host.
- [ ] Verify setup account identity and Enterprise context.
- [ ] Store recovery material in approved administrative vault.
- [ ] Confirm setup account is not a daily developer or automation identity.
- [ ] Verify Enterprise owner/admin roles and recovery paths.

**Exit evidence:** Enterprise identity snapshot, owner/role evidence, setup-account and recovery verification.

### P2 — IdP authentication and SCIM
- [ ] Confirm selected IdP and current EMU compatibility.
- [ ] Use provider-specific SAML or supported OIDC; do not assume OIDC support for every IdP.
- [ ] Configure the correct GitHub.com or GHE.com application/template.
- [ ] Verify issuer, identifier, sign-on URL, certificate/metadata, and required attributes.
- [ ] Test authentication with one controlled identity.
- [ ] Configure supported SCIM provisioning; store provisioning credentials only in Secret Manager.
- [ ] Provision one test user and group.
- [ ] Verify create, update, suspend/deprovision, reinstate, and group mapping behavior.
- [ ] Test break-glass recovery and IdP outage procedure.

**Exit evidence:** redacted SSO test, SCIM lifecycle report, group mapping and recovery evidence.

### P3 — Organization and baseline controls
- [ ] Create organization inside verified EMU Enterprise.
- [ ] Record exact organization login and immutable organization ID.
- [ ] Apply least-privilege membership/team policies and repository creation restrictions.
- [ ] Configure audit-log retention/export and security notification routing.
- [ ] Configure enterprise/organization rulesets.
- [ ] Protect main; verify main write, force-push, deletion, and bypass denial.
- [ ] Ensure Gateway has no ruleset bypass route.

**Exit evidence:** organization identity, team/role mapping, ruleset export, negative branch-protection tests.

### P4 — PAT and credential policy
- [ ] Set fine-grained PAT maximum lifetime to 45 days.
- [ ] Require fine-grained PAT approval.
- [ ] Restrict repository access to selected repositories where supported.
- [ ] Restrict classic PAT access to Enterprise resources unless reviewed exception exists.
- [ ] Test policy behavior; do not assume retroactive revocation of every existing token.
- [ ] Prefer GitHub App installation tokens for non-interactive automation.
- [ ] Define credential registry: credential ID, principal, owner, repository scope, permission manifest, issue/expiry metadata, policy version, Secret Manager reference.
- [ ] Reject missing or unverified metadata.
- [ ] Enforce branch restrictions through rulesets and Gateway, not assumed PAT branch scoping.
- [ ] Prohibit secrets in source, Git config, remote URLs, arguments, environment dumps, logs, and CI artifacts.

**Exit evidence:** redacted policy export, test-token metadata (never token value), approval record, registry schema.

### P5 — GitHub App and workload identity
- [ ] Register App(s) with separated minimum permission profiles.
- [ ] Record App ID, owner, and permission manifest.
- [ ] Install App at required Enterprise/org/repository scope; Enterprise installation does not imply repository access.
- [ ] Verify installation ID and exact repository selection.
- [ ] Configure workload identity federation to approved Secret Manager.
- [ ] Keep App private keys in Secret Manager only.
- [ ] Generate installation tokens only after IPL/Gateway authorization.
- [ ] Request minimum permission/repository subsets and validate returned scope/expiry.
- [ ] Verify one-hour installation-token expiry and refresh.
- [ ] Keep installation tokens memory-only.

**Exit evidence:** App/installation identity, permission diff, workload federation and token lifecycle tests.

### P6 — Conditional security entitlements (dormant until verified)
- [ ] Verify Code Security entitlement and Dependency Graph for every target repository.
- [ ] Verify enterprise license-policy and ruleset administration capability.
- [ ] Obtain Legal approval for SPDX allowlist; examples are not policy.
- [ ] Configure license rollout inactive → evaluate → active only after policy approval.
- [ ] Verify exact base/head dependency snapshots before promotion.
- [ ] Assign least-privilege Enterprise Open-Source License Manager.
- [ ] Verify Secret Protection entitlement.
- [ ] Apply custom security configuration to selected repositories; creation alone is insufficient.
- [ ] Configure delegated bypass at one central scope.
- [ ] Assign human reviewers; keep exemptions empty by default.
- [ ] Test seven-day request expiry, review, denial, and audit lifecycle.
- [ ] Never log secret values or auto-approve bypass requests.

**Exit evidence:** entitlement snapshot, approved policy, base/head snapshot evidence, applied configuration status, human review test. If unavailable, record NOT_AVAILABLE and keep module disabled.

### P7 — Repository migration assessment
- [ ] Confirm source owner type and source repository ID.
- [ ] Do not use ordinary transfer directly from the personal account into EMU.
- [ ] Assess GitHub Enterprise Importer compatibility for exact source/target arrangement.
- [ ] Assess a standard non-EMU source organization only if required; do not move source before access/metadata review.
- [ ] Run trial migration only after destination organization exists and owners approve.
- [ ] Validate logs, branches, tags, issues, PRs, releases, settings, Actions secrets/variables, webhooks, projects, permissions, and security configuration coverage.
- [ ] If Git mirror fallback is used, track GitHub metadata as separate tasks.
- [ ] Plan source write freeze because GEI does not support delta migrations.
- [ ] Approve cutover and rollback/reconciliation plan before production migration.

**Exit evidence:** signed migration assessment, trial report, object coverage matrix, cutover plan. This checklist does not authorize migration.

### P8 — IPL/Gateway integration readiness
- [ ] Bind workload identity to IdP subject and approved runtime audience.
- [ ] Verify Enterprise ID, organization ID, repository ID, and repository full name independently.
- [ ] Verify App ID, installation ID, repository access, permission subset, and token expiry.
- [ ] Register REST endpoint contracts and GraphQL operation contracts separately.
- [ ] Enforce method/operation, exact owner/repository, branch, expected SHA, and policy version.
- [ ] Evaluate IPL policy before credential resolution.
- [ ] Resolve credentials only after ALLOW.
- [ ] Enforce ALLOW / DENY / MODIFY / ESCALATE.
- [ ] Validate response status, body, headers, resource identity, and resulting state.
- [ ] Bind evidence to repository ID, commit SHA, workflow run, policy version, principal, credential ID, trace ID, timestamp, and SHA-256.
- [ ] Persist audit/state without secret values.
- [ ] Prove unknown identity, missing evidence, wrong owner, expired token, wrong installation, unregistered operation, and main write fail closed.

**Exit evidence:** contract tests, authorization matrix, negative-test report, evidence-integrity validation.

### P9 — CI and controlled activation
- [ ] Run focused positive and negative contract tests.
- [ ] Run full regression.
- [ ] Produce JUnit evidence and verification-report.json.
- [ ] Bind required evidence to exact commit and workflow run.
- [ ] Fail on missing, stale, malformed, wrong-repository, or wrong-commit evidence.
- [ ] Independently verify server-side main protection.
- [ ] Obtain Platform Engineering and Security review.
- [ ] Record human production-activation approval.
- [ ] Activate only verified adapter scope; keep unverified modules dormant.
- [ ] Record rollback/disable procedure and monitoring owner.

**Exit evidence:** passing CI run, immutable evidence manifest, server-side ruleset verification, human approval, activation record.

## 4. Global stop conditions

Stop and retain PENDING / NOT_AVAILABLE if ownership, IdP/SCIM, credential scope, Secret Manager, rulesets, entitlement, migration compatibility, evidence integrity, or required human approval is unknown or fails. Unknown is not allowed. Do not weaken controls to make a gate pass.

## 5. Evidence record contract

Every applicable record should carry evidence_id, gate_id, status, enterprise_id, organization_id, repository_id, repository_full_name, commit_sha, principal_id, policy_id, policy_version, workflow_run_id, trace_id, created_at, sha256, and approver_id. Do not include PATs, private keys, SCIM bearer tokens, installation tokens, recovery codes, or actual secret values.

## 6. Activation rule

Activation requires PASS evidence for all applicable gates P0-P9, verified entitlement for conditional modules, and recorded human approval. A checkbox without evidence does not satisfy a gate.

**Current baseline:** planning only. Enterprise provisioning, IdP/SCIM, App installation, migration, and production activation remain unperformed.
