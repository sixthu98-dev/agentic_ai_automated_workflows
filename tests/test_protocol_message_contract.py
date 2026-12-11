import pytest

from data_platform.contracts.boundary_checks import (
    validate_layer_boundary,
    validate_protocol_message,
)


def valid_message():
    return {
        "message_id": "msg-001",
        "message_type": "task.request",
        "schema_version": "1.0",
        "source_layer": "intelligence",
        "target_layer": "orchestration",
        "payload": {"goal": "verify-contract"},
    }


def test_protocol_message_contract_accepts_valid_envelope():
    assert validate_protocol_message(valid_message()) == []


def test_protocol_message_contract_rejects_missing_fields():
    errors = validate_protocol_message({"message_id": "msg-001"})
    assert "missing required field: message_type" in errors
    assert "missing required field: payload" in errors


def test_protocol_message_contract_rejects_unknown_layer():
    message = valid_message()
    message["target_layer"] = "unregistered_runtime"
    assert "target_layer is not an allowed architecture layer" in (
        validate_protocol_message(message)
    )


@pytest.mark.parametrize("invalid_layer", ["", "   ", None, [], {}, 42])
@pytest.mark.parametrize("field", ["source_layer", "target_layer"])
def test_protocol_message_contract_rejects_non_string_or_empty_layers(
    field, invalid_layer
):
    message = valid_message()
    message[field] = invalid_layer
    errors = validate_protocol_message(message)
    assert f"{field} must be a non-empty string" in errors


def test_protocol_message_contract_rejects_unsupported_schema_version():
    message = valid_message()
    message["schema_version"] = "9.9"
    assert "schema_version must be '1.0'" in validate_protocol_message(message)


def test_layer_boundary_allows_only_registered_layers():
    assert validate_layer_boundary("governance", "integration")
    assert not validate_layer_boundary("governance", "unknown")


@pytest.mark.parametrize("invalid_layer", ["", "  ", None, [], {}, 42])
def test_layer_boundary_rejects_invalid_layer_types_and_empty_values(invalid_layer):
    assert not validate_layer_boundary(invalid_layer, "integration")
    assert not validate_layer_boundary("governance", invalid_layer)
