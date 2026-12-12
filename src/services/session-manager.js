import { randomBytes } from "node:crypto";
function invokeSessionMethod(sessionObject, methodName) {
  return new Promise((resolve, reject) => {
    sessionObject[methodName]((error) => error ? reject(error) : resolve());
  });
}
export async function establishAuthenticatedSession(request, identity) {
  await invokeSessionMethod(request.session, "regenerate");
  request.session.auth = {
    userId: identity.userId, tenantId: identity.tenantId, provider: identity.provider,
    profileId: identity.profileId, authenticatedAt: Date.now(), lastActivityAt: Date.now()
  };
  request.session.csrfToken = randomBytes(32).toString("hex");
  await invokeSessionMethod(request.session, "save");
}
export async function destroyAuthenticatedSession(request) {
  await invokeSessionMethod(request.session, "destroy");
}
