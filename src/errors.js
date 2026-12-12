export class SsoError extends Error {
  constructor(code, statusCode = 400) {
    super(code);
    this.name = "SsoError";
    this.code = code;
    this.statusCode = statusCode;
  }
}
export class StateBindingError extends SsoError {
  constructor() {
    super("STATE_SESSION_BINDING_FAILED", 401);
    this.name = "StateBindingError";
  }
}
export class GovernanceDeniedError extends SsoError {
  constructor() {
    super("GOVERNANCE_DENIED", 403);
    this.name = "GovernanceDeniedError";
  }
}
export class InvalidIdentityError extends SsoError {
  constructor() {
    super("IDENTITY_NOT_ALLOWED", 401);
    this.name = "InvalidIdentityError";
  }
}
