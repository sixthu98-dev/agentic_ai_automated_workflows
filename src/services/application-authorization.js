export class ApplicationAuthorizationService {
  constructor(identityRepository) { this.identityRepository = identityRepository; }
  async isAllowed({ identity, resource, operation }) {
    if (!identity || !identity.userId || !identity.tenantId ||
        typeof resource !== "string" || typeof operation !== "string") return false;
    return this.identityRepository.isAuthorized({
      userId: identity.userId, tenantId: identity.tenantId, resource, operation
    });
  }
}
