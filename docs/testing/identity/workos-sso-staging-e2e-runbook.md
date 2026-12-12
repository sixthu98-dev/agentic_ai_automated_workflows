# WorkOS SSO Staging E2E Runbook

- Runtime branch: feat/workos-sso-runtime-acceptance-20261211
- Workflow: .github/workflows/workos-sso-staging-e2e.yml
- GitHub Environment: workos-sso-staging
- SSO mode: Standalone WorkOS SSO API; AuthKit must remain disabled for this test.

## 1. WorkOS staging configuration

Use the WorkOS Staging environment only. It includes a default Test Organization and an active Test Identity Provider connection. Configure the staging application's allowed redirect URI to exactly:

    http://127.0.0.1:3000/auth/sso/callback

Read the Test SSO dashboard instructions and copy the staging Test Organization's actual organization ID and active Test IdP connection ID. Do not copy production IDs or use a customer IdP for this automated test.

## 2. GitHub Environment configuration

Create or verify the repository Environment named workos-sso-staging. Restrict deployment to the runtime feature branch; add a required reviewer if repository settings support it.

Create these Environment secrets:

| Secret | Required value |
|---|---|
| WORKOS_API_KEY | Staging-only WorkOS API key |
| WORKOS_CLIENT_ID | Staging application Client ID |
| WORKOS_REDIRECT_URI | Exact callback URI above |
| SSO_CONNECTIONS_JSON | Server-side allowlist containing the actual staging Test IdP connection |
| SSO_ORGANIZATION_TENANT_MAP | Trusted staging WorkOS organization-to-local-tenant map |
| SESSION_SECRET | Random secret with at least 32 characters |

Set the Environment variable TEST_SSO_PROVIDER_KEY to primary, or to the matching configured allowlist key.

Example structure only — replace illustrative IDs with the exact values shown by the WorkOS Staging Dashboard:

    [
      {
        "key": "primary",
        "connectionId": "conn_staging_test_idp_replace_me",
        "organizationId": "org_staging_test_replace_me"
      }
    ]

    {
      "org_staging_test_replace_me": "tenant_sso_staging"
    }

Never paste API keys or session secrets into chat, source files, workflow YAML, issue comments, or logs. Do not reuse production credentials in staging or vice versa.

## 3. Dispatch

1. Open GitHub Actions for this repository.
2. Select WorkOS SSO Staging End-to-End Acceptance.
3. Choose branch feat/workos-sso-runtime-acceptance-20261211.
4. Select Run workflow.
5. Confirm the run uses the workos-sso-staging Environment and inspect the JUnit/artifact output.

The workflow starts ephemeral Redis and PostgreSQL containers, runs npm ci, applies the migration, installs Chromium, starts the runtime, and uses Playwright against WorkOS' real staging Test IdP.

## 4. E2E acceptance assertions

The automated flow performs two SP-initiated logins using a run-specific @example.com test address:

1. First login has no local identity link. The callback must be denied and a PENDING external profile reference recorded. No local account is auto-provisioned.
2. The test harness performs an explicit test-fixture identity link in its ephemeral database, creates a scoped test permission, and marks the pending row LINKED. This simulates an approved link for E2E only; it is not a production admin workflow.
3. Second real WorkOS staging login must establish the session and demonstrate session-ID rotation.
4. The mapped local actor must pass the specifically granted protected-resource request.
5. CSRF-protected logout must destroy the session; a subsequent session query must return unauthenticated.

A successful CI run using mock WorkOS responses is not proof of this staging E2E. Only the manually dispatched workflow and its passing JUnit artifact establish live Test IdP coverage.

## 5. Failure handling

The workflow fails closed when Environment secrets, callback configuration, tenant mapping, dependencies, Test IdP flow, identity-link assertions, session rotation, protected-resource authorization, or logout fail. Inspect JUnit and failure screenshot/application log artifacts. Review logs for accidental secret exposure before external sharing.

If the Test IdP UI changes, update Playwright locators only after checking the current WorkOS Test SSO flow; do not weaken callback, identity, session, authorization, or logout assertions.

## 6. Current execution status

Workflow and browser test are committed, but the live workflow has not been dispatched because the staging Environment secrets and connection IDs are account-specific configuration. Gate B remains NOT ACCEPTED until the real staging run passes and an independent reviewer records acceptance.
