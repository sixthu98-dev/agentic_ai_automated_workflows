"""Sanitized HTTP error responses for request validation failures."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def _validation_error_response(
    _request: Request, _exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": "request validation failed"},
    )


def add_validation_error_sanitizer(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_error_response)
