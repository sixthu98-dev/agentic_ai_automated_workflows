"""Validation for the repository's minimal JSON protocol-message envelope.

The repository does not yet define an application-specific wire protocol. This
module therefore establishes only a small, version-agnostic envelope contract:
message identifiers/type/source/trace identifiers are non-empty strings, and
payload is a JSON-object-like mapping. Additional envelope keys are allowed so
that domain-specific protocol extensions remain backwards-compatible.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

_REQUIRED_TEXT_FIELDS = ("message_id", "message_type", "source", "trace_id")


@dataclass(frozen=True)
class ProtocolValidation:
    """Deterministic validation result for a protocol message."""

    valid: bool
    errors: tuple[str, ...] = ()


def validate_protocol_message(message: Any) -> ProtocolValidation:
    """Validate a message envelope without mutating the supplied mapping.

    Required fields:
      * message_id, message_type, source and trace_id: non-empty strings after
        whitespace trimming.
      * payload: a mapping representing a JSON object.

    Unknown keys are intentionally accepted as extension fields.
    """

    if not isinstance(message, Mapping):
        return ProtocolValidation(False, ("message_must_be_object",))

    errors: list[str] = []
    for field in _REQUIRED_TEXT_FIELDS:
        if field not in message:
            errors.append(f"missing_required_field:{field}")
            continue
        value = message[field]
        if not isinstance(value, str):
            errors.append(f"field_must_be_string:{field}")
        elif not value.strip():
            errors.append(f"field_must_be_non_empty:{field}")

    if "payload" not in message:
        errors.append("missing_required_field:payload")
    elif not isinstance(message["payload"], Mapping):
        errors.append("payload_must_be_object")

    return ProtocolValidation(not errors, tuple(errors))
