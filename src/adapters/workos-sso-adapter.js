import { WorkOS } from "@workos-inc/node";
export class WorkOSSsoAdapter {
  constructor(config, client = null) {
    this.client = client || new WorkOS(config.workosApiKey, {
      timeout: config.workosApiTimeoutMs,
      maxRetries: 0
    });
    if (!this.client.sso ||
        typeof this.client.sso.getAuthorizationUrl !== "function" ||
        typeof this.client.sso.getProfileAndToken !== "function") {
      throw new Error("Pinned WorkOS SDK does not expose the required standalone SSO API");
    }
    this.clientId = config.workosClientId;
    this.redirectUri = config.workosRedirectUri;
  }
  getAuthorizationUrl({ connectionId, state }) {
    return this.client.sso.getAuthorizationUrl({
      connection: connectionId,
      clientId: this.clientId,
      redirectUri: this.redirectUri,
      state
    });
  }
  async exchangeCode(code) {
    const result = await this.client.sso.getProfileAndToken({ code, clientId: this.clientId });
    return { profile: result && result.profile };
  }
}
