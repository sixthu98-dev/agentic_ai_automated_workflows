export class IplDecisionEngine {
  constructor(config) { this.config = config; }
  evaluate({ operation, context }) {
    if (operation === "sso.login.initiate") {
      const allowed = Boolean(this.config.connections[context.providerKey]);
      return { outcome: allowed ? "ALLOW" : "DENY", policyId: "SSO-PROVIDER-ALLOWLIST" };
    }
    if (operation === "workos.sso.exchange_code") {
      const transaction = context && context.transaction;
      const allowed = context.principal === "PRE_AUTHENTICATED" &&
        transaction && transaction.consumed === true &&
        typeof transaction.id === "string" &&
        typeof transaction.expectedOrganizationId === "string" &&
        typeof transaction.expectedTenantId === "string" &&
        typeof transaction.connectionId === "string";
      return { outcome: allowed ? "ALLOW" : "DENY", policyId: "SSO-PREAUTH-EXCHANGE-BOUNDARY" };
    }
    return { outcome: "DENY", policyId: "DEFAULT-DENY" };
  }
}
