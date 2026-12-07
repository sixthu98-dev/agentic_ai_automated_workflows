"""Fail-closed protocol and layer-boundary contract checks."""

from collections.abc import Mapping
from typing import Any

ALLOWED_LAYERS = frozenset(
    {
        "intelligence",
        "governance",
        "orchestration",
        "integration",
        "external_system",
        "quality_assurance",
    }
)
REQUIRED_MESSAGE_FIELDS = (
    "message_id",
    "message_type",
    "schema_version",
    "source_layer",
    "target_layer",
    "payload",
)


def _is_allowed_layer(value: Any) -> bool:
    """Check type and non-empty value before allowlist membership."""
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value in ALLOWED_LAYERS
    )


def validate_protocol_message(message: Any) -> list[str]:
    """Return contract violations; an empty list means the envelope is valid."""
    if not isinstance(message, Mapping):
        return ["message must be a mapping"]

    errors = [
        f"missing required field: {field}"
        for field in REQUIRED_MESSAGE_FIELDS
        if field not in message
    ]
    if errors:
        return errors

    for field in ("message_id", "message_type", "schema_version"):
        if not isinstance(message[field], str) or not message[field].strip():
            errors.append(f"{field} must be a non-empty string")

    if message["schema_version"] != "1.0":
        errors.append("schema_version must be '1.0'")

    for field in ("source_layer", "target_layer"):
        value = message[field]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} must be a non-empty string")
        elif value not in ALLOWED_LAYERS:
            errors.append(f"{field} is not an allowed architecture layer")

    if not isinstance(message["payload"], Mapping):
        errors.append("payload must be a mapping")

    return errors


def validate_layer_boundary(source_layer: Any, target_layer: Any) -> bool:
    """Allow only non-empty registered layer names at both ends."""
    return _is_allowed_layer(source_layer) and _is_allowed_layer(target_layer)
