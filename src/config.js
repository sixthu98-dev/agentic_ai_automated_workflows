function required(env, key) {
  const value = env[key];
  if (typeof value !== "string" || value.trim() === "") throw new Error("Missing required environment variable: " + key);
  return value.trim();
}
function positiveInteger(env, key) {
  const value = Number(required(env, key));
  if (!Number.isSafeInteger(value) || value <= 0) throw new Error("Invalid positive integer configuration: " + key);
  return value;
}
function parseBoolean(value, key) {
  if (value === "true") return true;
  if (value === "false") return false;
  throw new Error("Expected true or false for " + key);
}
function parseJson(env, key) {
  try { return JSON.parse(required(env, key)); }
  catch { throw new Error("Invalid JSON configuration: " + key); }
}
export function loadConfig(env = process.env) {
  const nodeEnv = env.NODE_ENV || "development";
  const sessionSecret = required(env, "SESSION_SECRET");
  if (sessionSecret.length < 32) throw new Error("SESSION_SECRET must contain at least 32 characters");
  const connectionRows = parseJson(env, "SSO_CONNECTIONS_JSON");
  if (!Array.isArray(connectionRows) || connectionRows.length === 0) throw new Error("SSO_CONNECTIONS_JSON must be a non-empty array");
  const connections = Object.create(null);
  for (const row of connectionRows) {
    if (!row || typeof row.key !== "string" || !/^[a-z0-9_-]{1,48}$/i.test(row.key)) throw new Error("Invalid SSO connection key");
    if (connections[row.key]) throw new Error("Duplicate SSO connection key");
    if (typeof row.connectionId !== "string" || row.connectionId.length < 5) throw new Error("Invalid WorkOS connection ID");
    if (typeof row.organizationId !== "string" || row.organizationId.length < 5) throw new Error("Invalid WorkOS organization ID");
    connections[row.key] = { key: row.key, connectionId: row.connectionId, organizationId: row.organizationId };
  }
  const organizationTenantMap = parseJson(env, "SSO_ORGANIZATION_TENANT_MAP");
  if (!organizationTenantMap || Array.isArray(organizationTenantMap) || typeof organizationTenantMap !== "object") {
    throw new Error("SSO_ORGANIZATION_TENANT_MAP must be a JSON object");
  }
  for (const connection of Object.values(connections)) {
    if (typeof organizationTenantMap[connection.organizationId] !== "string" || !organizationTenantMap[connection.organizationId].trim()) {
      throw new Error("Every configured WorkOS organization must map to a trusted local tenant");
    }
  }
  const cookieSecure = parseBoolean(required(env, "SESSION_COOKIE_SECURE"), "SESSION_COOKIE_SECURE");
  const cookieSameSite = required(env, "SESSION_COOKIE_SAME_SITE").toLowerCase();
  if (!["lax", "strict", "none"].includes(cookieSameSite)) throw new Error("SESSION_COOKIE_SAME_SITE must be lax, strict, or none");
  if (cookieSameSite === "none" && !cookieSecure) throw new Error("SameSite=None requires Secure cookies");
  if (nodeEnv === "production" && !cookieSecure) throw new Error("Production requires SESSION_COOKIE_SECURE=true");
  const workosRedirectUri = required(env, "WORKOS_REDIRECT_URI");
  let redirectUrl;
  try {
    redirectUrl = new URL(workosRedirectUri);
  } catch {
    throw new Error("WORKOS_REDIRECT_URI must be a valid absolute URL");
  }
  if (!["http:", "https:"].includes(redirectUrl.protocol)) {
    throw new Error("WORKOS_REDIRECT_URI must use HTTP or HTTPS");
  }
  if (nodeEnv === "production" && redirectUrl.protocol !== "https:") {
    throw new Error("Production requires an HTTPS WorkOS callback URI");
  }
  const stateTtlSeconds = positiveInteger(env, "SSO_STATE_TTL_SECONDS");
  if (stateTtlSeconds < 60 || stateTtlSeconds > 600) throw new Error("SSO_STATE_TTL_SECONDS must be between 60 and 600");
  return {
    nodeEnv,
    port: Number(env.PORT || 3000),
    workosApiKey: required(env, "WORKOS_API_KEY"),
    workosClientId: required(env, "WORKOS_CLIENT_ID"),
    workosRedirectUri,
    workosApiTimeoutMs: positiveInteger(env, "WORKOS_API_TIMEOUT_MS"),
    connections,
    organizationTenantMap,
    stateTtlSeconds,
    sessionSecret,
    sessionCookieName: env.SESSION_COOKIE_NAME || "sso.sid",
    sessionCookieSecure: cookieSecure,
    sessionCookieSameSite: cookieSameSite,
    sessionCookieDomain: env.SESSION_COOKIE_DOMAIN || undefined,
    sessionIdleSeconds: positiveInteger(env, "SESSION_IDLE_TIMEOUT_SECONDS"),
    sessionAbsoluteSeconds: positiveInteger(env, "SESSION_ABSOLUTE_TIMEOUT_SECONDS"),
    trustProxy: parseBoolean(required(env, "TRUST_PROXY"), "TRUST_PROXY"),
    redisUrl: required(env, "REDIS_URL"),
    databaseUrl: required(env, "DATABASE_URL")
  };
}
