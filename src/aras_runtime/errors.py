class ArasError(Exception):
    """Base exception for ARAS contract failures."""


class RunNotFound(ArasError):
    """The run does not exist in the supplied tenant scope."""


class TenantBoundaryViolation(ArasError):
    """A checkpoint, approval, or run was accessed from another tenant scope."""


class StateConflict(ArasError):
    """Optimistic state-version compare-and-swap failed."""


class IdempotencyConflict(ArasError):
    """An idempotency key was reused with different canonical arguments."""


class CheckpointIntegrityError(ArasError):
    """A checkpoint is stale, mismatched, or fails integrity verification."""


class GovernanceUnavailable(ArasError):
    """The Gateway is unavailable; the operation must fail closed."""


class InvalidGatewayDecision(ArasError):
    """The Gateway returned an unknown or malformed decision."""


class ApprovalError(ArasError):
    """An approval token is invalid, expired, or not bound to this action."""


class AuditIntegrityError(ArasError):
    """Append-only audit chain validation failed."""
