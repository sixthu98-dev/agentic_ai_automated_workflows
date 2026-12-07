import pytest

from quality_assurance.protocol_contract import validate_protocol_message


pytestmark = pytest.mark.protocol_message_contract


@pytest.fixture
def valid_message():
    return {
        "message_id": "msg-001",
        "message_type": "task.created",
        "source": "orchestrator",
        "trace_id": "trace-001",
        "payload": {"task_id": "task-001"},
    }


def test_accepts_valid_protocol_message(valid_message):
    result = validate_protocol_message(valid_message)

    assert result.valid is True
    assert result.errors == ()


@pytest.mark.parametrize(
    "field",
    ["message_id", "message_type", "source", "trace_id", "payload"],
)
def test_rejects_missing_required_field(valid_message, field):
    del valid_message[field]

    result = validate_protocol_message(valid_message)

    assert result.valid is False
    assert f"missing_required_field:{field}" in result.errors


@pytest.mark.parametrize(
    "field",
    ["message_id", "message_type", "source", "trace_id"],
)
def test_rejects_blank_text_fields(valid_message, field):
    valid_message[field] = " \t "

    result = validate_protocol_message(valid_message)

    assert result.valid is False
    assert f"field_must_be_non_empty:{field}" in result.errors


@pytest.mark.parametrize(
    "field",
    ["message_id", "message_type", "source", "trace_id"],
)
def test_rejects_non_string_text_fields(valid_message, field):
    valid_message[field] = 123

    result = validate_protocol_message(valid_message)

    assert result.valid is False
    assert f"field_must_be_string:{field}" in result.errors


def test_rejects_non_object_payload(valid_message):
    valid_message["payload"] = ["not", "an", "object"]

    result = validate_protocol_message(valid_message)

    assert result.valid is False
    assert "payload_must_be_object" in result.errors


def test_accepts_extension_fields(valid_message):
    valid_message["tenant_id"] = "tenant-001"
    valid_message["schema_version"] = "1.0"

    result = validate_protocol_message(valid_message)

    assert result.valid is True


def test_rejects_non_object_message():
    result = validate_protocol_message(["not", "an", "object"])

    assert result.valid is False
    assert result.errors == ("message_must_be_object",)
