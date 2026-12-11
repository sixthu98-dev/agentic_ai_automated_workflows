import { randomUUID } from "node:crypto";
import { createOAuthState, sha256 } from "../security/crypto.js";
import { GovernanceDeniedError, InvalidIdentityError, SsoError, StateBindingError } from "../errors.js";
function validProfile(profile) {
  return Boolean(profile && typeof profile.id === "string" && profile.id.length > 0 && profile.id.length <= 256 &&
    typeof profile.organizationId === "string" && profile.organizationId.length > 0 &&
    typeof profile.connectionId === "string" && profile.connectionId.length > 0);
}
export class SsoOrchestrator {
  constructor({ config, workosAdapter, transactionStore, identityRepository, auditSink, ipl, gateway, now = () => Date.now() }) {
    Object.assign(this, { config, workosAdapter, transactionStore, identityRepository, auditSink, ipl, gateway, now });
  }
  async beginLogin({ providerKey, sessionId }) {
    const provider = this.config.connections[providerKey];
    const decision = this.ipl.evaluate({ operation: "sso.login.initiate", context: { providerKey } });
    if (!provider || decision.outcome !== "ALLOW") throw new SsoError("INVALID_LOGIN_PROVIDER", 400);
    const expectedTenantId = this.config.organizationTenantMap[provider.organizationId];
    if (!expectedTenantId) throw new SsoError("UNKNOWN_ORGANIZATION", 401);

    const state = createOAuthState();
    const transaction = {
      id: randomUUID(), providerKey, connectionId: provider.connectionId,
      expectedOrganizationId: provider.organizationId, expectedTenantId,
      sessionBinding: sha256(sessionId), createdAt: this.now(),
      expiresAt: this.now() + this.config.stateTtlSeconds * 1000
    };
    await this.transactionStore.create(state, transaction, this.config.stateTtlSeconds);
    const authorizationUrl = this.workosAdapter.getAuthorizationUrl({ connectionId: provider.connectionId, state });
    const parsedUrl = new URL(authorizationUrl);
    if (parsedUrl.protocol !== "https:" || parsedUrl.hostname !== "api.workos.com" || parsedUrl.pathname !== "/sso/authorize") {
      throw new SsoError("INVALID_AUTHORIZATION_ENDPOINT", 502);
    }
    await this.auditSink.write({
      eventType: "SSO_LOGIN_INITIATED", outcome: "ALLOW", transactionId: transaction.id,
      providerKey, organizationId: provider.organizationId, tenantId: expectedTenantId,
      metadata: { stateDigestStored: true }
    });
    return authorizationUrl;
  }

  async completeCallback({ state, code, providerError, sessionId }) {
    if (typeof state !== "string" || state.length < 32 || state.length > 256) throw new SsoError("INVALID_OAUTH_STATE", 401);
    let transaction;
    try {
      transaction = await this.transactionStore.consume(state, sessionId);
    } catch (error) {
      if (error instanceof StateBindingError || error.code === "STATE_SESSION_BINDING_FAILED") {
        throw new SsoError("INVALID_OAUTH_STATE", 401);
      }
      throw error;
    }
    if (!transaction) throw new SsoError("INVALID_OAUTH_STATE", 401);
    const provider = this.config.connections[transaction.providerKey];
    if (!provider || provider.connectionId !== transaction.connectionId ||
        provider.organizationId !== transaction.expectedOrganizationId) {
      throw new SsoError("INVALID_LOGIN_TRANSACTION", 401);
    }
    if (typeof providerError === "string" && providerError.length > 0) {
      await this.auditSink.write({
        eventType: "SSO_PROVIDER_CALLBACK_ERROR", outcome: "DENY",
        transactionId: transaction.id, providerKey: transaction.providerKey,
        organizationId: transaction.expectedOrganizationId, tenantId: transaction.expectedTenantId,
        metadata: { providerErrorReceived: true }
      });
      throw new SsoError("SSO_PROVIDER_DENIED", 400);
    }
    if (typeof code !== "string" || code.length === 0 || code.length > 4096) {
      throw new SsoError("MISSING_OR_INVALID_AUTHORIZATION_CODE", 400);
    }

    const context = { principal: "PRE_AUTHENTICATED", transaction: { ...transaction, consumed: true } };
    let profile;
    try {
      profile = await this.gateway.execute({
        operation: "workos.sso.exchange_code", context,
        action: () => this.workosAdapter.exchangeCode(code),
        validateResponse: async (response) => {
          const candidate = response && response.profile;
          if (!validProfile(candidate)) throw new SsoError("INVALID_WORKOS_PROFILE", 401);
          if (candidate.organizationId !== transaction.expectedOrganizationId ||
              candidate.connectionId !== transaction.connectionId) {
            throw new SsoError("WORKOS_ORGANIZATION_MISMATCH", 401);
          }
          return candidate;
        }
      });
    } catch (error) {
      if (error instanceof SsoError || error instanceof GovernanceDeniedError) throw error;
      throw new SsoError("WORKOS_EXCHANGE_FAILED", 502);
    }

    const identity = await this.identityRepository.resolveIdentity({
      organizationId: transaction.expectedOrganizationId,
      tenantId: transaction.expectedTenantId,
      profileId: profile.id
    });
    if (!identity || identity.tenantId !== transaction.expectedTenantId ||
        typeof identity.userId !== "string" || identity.userId.length === 0) throw new InvalidIdentityError();

    await this.auditSink.write({
      eventType: "SSO_IDENTITY_RESOLVED", outcome: "ALLOW",
      transactionId: transaction.id, providerKey: transaction.providerKey,
      organizationId: transaction.expectedOrganizationId, tenantId: identity.tenantId,
      userId: identity.userId, metadata: { stableProfileIdentifierUsed: true }
    });
    return { userId: identity.userId, tenantId: identity.tenantId, provider: "workos-sso", profileId: profile.id };
  }
}
