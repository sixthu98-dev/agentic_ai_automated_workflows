"""Strict validation for OpenAI-compatible chat-completion responses."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any


class ResponseValidationError(ValueError):
    pass


def validate_chat_completion_response(
    response: Any, *, max_output_chars: int = 1_000_000,
) -> str:
    if response is None:
        raise ResponseValidationError("provider returned no response object")
    if getattr(response, "error", None) is not None:
        raise ResponseValidationError("provider response contains an error")
    status = getattr(response, "status", None)
    if status in {"incomplete", "failed", "cancelled"}:
        raise ResponseValidationError("provider response status is not complete")
    incomplete = getattr(response, "incomplete_details", None)
    if incomplete is not None:
        raise ResponseValidationError("provider response is incomplete")
    choices = getattr(response, "choices", None)
    if not isinstance(choices, Sequence) or isinstance(choices, (str, bytes)) or not choices:
        raise ResponseValidationError("provider response choices are missing or invalid")
    choice = choices[0]
    finish_reason = getattr(choice, "finish_reason", None)
    if finish_reason in {"length", "content_filter"}:
        raise ResponseValidationError("provider response did not complete successfully")
    message = getattr(choice, "message", None)
    if message is None or not hasattr(message, "content"):
        raise ResponseValidationError("provider response message content is missing")
    content = message.content
    if not isinstance(content, str):
        raise ResponseValidationError("provider response content must be a string")
    if len(content) > max_output_chars:
        raise ResponseValidationError("provider response exceeds configured output limit")
    return content
