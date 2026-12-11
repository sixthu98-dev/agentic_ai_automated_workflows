import test from "node:test";
import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { Pool } from "pg";
import { chromium } from "playwright";

const required = [
  "WORKOS_API_KEY", "WORKOS_CLIENT_ID", "WORKOS_REDIRECT_URI",
  "SSO_CONNECTIONS_JSON", "SSO_ORGANIZATION_TENANT_MAP", "SESSION_SECRET",
  "DATABASE_URL", "TEST_SSO_PROVIDER_KEY", "TEST_SSO_USER_EMAIL",
  "TEST_SSO_FIRST_NAME", "TEST_SSO_LAST_NAME", "APP_BASE_URL"
];
for (const name of required) {
  if (!process.env[name]) throw new Error("Missing required staging E2E configuration: " + name);
}

const appBaseUrl = new URL(process.env.APP_BASE_URL);
const callbackUrl = process.env.WORKOS_REDIRECT_URI;
const expectedCallback = new URL("/auth/sso/callback", appBaseUrl).toString();
if (callbackUrl !== expectedCallback) {
  throw new Error("WORKOS_REDIRECT_URI must match the configured local staging callback URL");
}
if (!process.env.TEST_SSO_USER_EMAIL.toLowerCase().endsWith("@example.com")) {
  throw new Error("TEST_SSO_USER_EMAIL must use WorkOS' reserved example.com test domain");
}

const providerKey = process.env.TEST_SSO_PROVIDER_KEY;
const connectionMap = JSON.parse(process.env.SSO_CONNECTIONS_JSON);
const tenantMap = JSON.parse(process.env.SSO_ORGANIZATION_TENANT_MAP);
const connection = connectionMap.find((row) => row.key === providerKey);
if (!connection) throw new Error("TEST_SSO_PROVIDER_KEY is not present in SSO_CONNECTIONS_JSON");
const tenantId = tenantMap[connection.organizationId];
if (!tenantId) throw new Error("Test WorkOS organization has no trusted local tenant mapping");

async function fillVisible(page, selectors, value, description) {
  for (const selector of selectors) {
    const locator = page.locator(selector).first();
    if (await locator.count() && await locator.isVisible()) {
      await locator.fill(value);
      return;
    }
  }
  const labels = page.getByLabel(new RegExp(description, "i")).first();
  if (await labels.count() && await labels.isVisible()) {
    await labels.fill(value);
    return;
  }
  throw new Error("WorkOS Test IdP did not expose the expected " + description + " field");
}

async function completeTestIdpForm(page) {
  await fillVisible(
    page,
    ['input[type="email"]', 'input[name*="email" i]', 'input[autocomplete="email"]'],
    process.env.TEST_SSO_USER_EMAIL,
    "email"
  );
  await fillVisible(
    page,
    ['input[name*="first" i]', 'input[autocomplete="given-name"]', 'input[placeholder*="first" i]'],
    process.env.TEST_SSO_FIRST_NAME,
    "first name"
  );
  await fillVisible(
    page,
    ['input[name*="last" i]', 'input[autocomplete="family-name"]', 'input[placeholder*="last" i]'],
    process.env.TEST_SSO_LAST_NAME,
    "last name"
  );

  const submit = page.getByRole("button", { name: /continue|next|sign in|submit/i }).last();
  if (await submit.count() && await submit.isVisible()) {
    await submit.click();
    return;
  }
  const fallback = page.locator('button[type="submit"], input[type="submit"]').last();
  if (await fallback.count() && await fallback.isVisible()) {
    await fallback.click();
    return;
  }
  throw new Error("WorkOS Test IdP submit control was not found");
}

async function runLogin(browser, expectedCallbackStatus) {
  const context = await browser.newContext();
  const page = await context.newPage();
  const callbackResponsePromise = page.waitForResponse((response) => {
    try {
      const url = new URL(response.url());
      return url.origin === appBaseUrl.origin && url.pathname === "/auth/sso/callback";
    } catch {
      return false;
    }
  }, { timeout: 120000 });

  const loginUrl = new URL("/auth/sso/login/" + encodeURIComponent(providerKey), appBaseUrl).toString();
  await page.goto(loginUrl, { waitUntil: "domcontentloaded" });
  await page.waitForURL((url) => url.origin !== appBaseUrl.origin, { timeout: 30000 });
  const cookiesBefore = await context.cookies(appBaseUrl.toString());
  const previousSession = cookiesBefore.find((cookie) => cookie.name === (process.env.SESSION_COOKIE_NAME || "sso.sid"));

  await completeTestIdpForm(page);
  const callbackResponse = await callbackResponsePromise;
  assert.equal(callbackResponse.status(), expectedCallbackStatus);
  await page.waitForURL((url) => url.origin === appBaseUrl.origin, { timeout: 120000 });

  return { context, page, previousSession };
}

test("STAGING-E2E-001 real WorkOS Test IdP login, explicit identity linking, authorization, session rotation, and logout", { timeout: 240000 }, async () => {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 3 });
  const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  let page;
  try {
    // First authenticate without a local mapping. The application must deny access but record a PENDING link.
    const first = await runLogin(browser, 401);
    page = first.page;
    const denied = await page.evaluate(async () => {
      const response = await fetch("/auth/session");
      return { status: response.status };
    });
    assert.equal(denied.status, 401);

    const pendingResult = await pool.query(
      "SELECT external_profile_id, status, expected_tenant_id FROM pending_sso_identity_links WHERE provider = $1 AND organization_id = $2 AND status = 'PENDING' ORDER BY last_seen_at DESC LIMIT 1",
      ["workos-sso", connection.organizationId]
    );
    assert.equal(pendingResult.rowCount, 1, "unknown WorkOS profile must be recorded as PENDING");
    const profileId = pendingResult.rows[0].external_profile_id;
    assert.equal(pendingResult.rows[0].expected_tenant_id, tenantId);

    // This test-only fixture step models an explicit tenant-admin link approval.
    const localUserId = "user-workos-staging-e2e";
    await pool.query(
      "INSERT INTO sso_identity_links (provider, organization_id, external_profile_id, tenant_id, local_user_id, active) VALUES ($1,$2,$3,$4,$5,TRUE) ON CONFLICT (provider, organization_id, external_profile_id) DO UPDATE SET tenant_id = EXCLUDED.tenant_id, local_user_id = EXCLUDED.local_user_id, active = TRUE",
      ["workos-sso", connection.organizationId, profileId, tenantId, localUserId]
    );
    await pool.query(
      "INSERT INTO application_permissions (tenant_id, local_user_id, resource, operation, enabled) VALUES ($1,$2,$3,$4,TRUE) ON CONFLICT (tenant_id, local_user_id, resource, operation) DO UPDATE SET enabled = TRUE",
      [tenantId, localUserId, "sso-e2e", "read"]
    );
    await pool.query(
      "UPDATE pending_sso_identity_links SET status = 'LINKED' WHERE provider = $1 AND organization_id = $2 AND external_profile_id = $3",
      ["workos-sso", connection.organizationId, profileId]
    );
    await first.context.close();

    // Repeat the real SP-initiated WorkOS flow after the external profile has been explicitly linked.
    const second = await runLogin(browser, 303);
    page = second.page;
    const cookiesAfter = await second.context.cookies(appBaseUrl.toString());
    const currentSession = cookiesAfter.find((cookie) => cookie.name === (process.env.SESSION_COOKIE_NAME || "sso.sid"));
    assert.ok(second.previousSession && currentSession, "session cookies must exist before and after authentication");
    assert.notEqual(currentSession.value, second.previousSession.value, "authenticated session identifier must rotate");

    const session = await page.evaluate(async () => {
      const response = await fetch("/auth/session");
      return { status: response.status, body: response.status === 200 ? await response.json() : null };
    });
    assert.equal(session.status, 200);
    assert.equal(session.body.userId, localUserId);
    assert.equal(session.body.tenantId, tenantId);

    const resource = await page.evaluate(async () => {
      const response = await fetch("/api/resources/sso-e2e/read");
      return { status: response.status };
    });
    assert.equal(resource.status, 200, "authenticated actor with local grant must reach the protected resource");

    const logout = await page.evaluate(async (csrfToken) => {
      const response = await fetch("/auth/logout", {
        method: "POST",
        headers: { "x-csrf-token": csrfToken }
      });
      return { status: response.status };
    }, session.body.csrfToken);
    assert.equal(logout.status, 204);

    const afterLogout = await page.evaluate(async () => {
      const response = await fetch("/auth/session");
      return { status: response.status };
    });
    assert.equal(afterLogout.status, 401);
  } catch (error) {
    await mkdir("artifacts/test-evidence", { recursive: true });
    if (page) {
      await page.screenshot({ path: "artifacts/test-evidence/workos-staging-e2e-failure.png", fullPage: true }).catch(() => {});
    }
    await writeFile(
      "artifacts/test-evidence/workos-staging-e2e-error.txt",
      String(error && error.stack ? error.stack : error),
      { mode: 0o600 }
    ).catch(() => {});
    throw error;
  } finally {
    await browser.close();
    await pool.end();
  }
});
