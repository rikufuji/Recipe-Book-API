"""One place that defines how every error looks.

Business code raises a small exception (NotFoundError, BadRequestError,
ConflictError); the handlers registered here turn it into JSON, so every
error response has the same shape:

    {"detail": "Recipe with id 99 not found"}

Validation failures add an "errors" list that names each invalid field.
"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for expected, client-caused errors."""

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class BadRequestError(AppError):
    """400 - the request is understood but cannot be accepted (e.g. unknown reference)."""

    status_code = 400


class NotFoundError(AppError):
    """404 - the requested resource does not exist."""

    status_code = 404

    def __init__(self, resource: str, resource_id: int):
        super().__init__(f"{resource} with id {resource_id} not found")


class ConflictError(AppError):
    """409 - the request clashes with existing data (duplicate name, item in use)."""

    status_code = 409


def _format_validation_errors(exc: RequestValidationError) -> list[dict]:
    """Convert pydantic's verbose error list into {location, field, message} items."""
    formatted = []
    for err in exc.errors():
        loc = err["loc"]
        if err["type"] == "json_invalid":
            # Malformed JSON: pydantic reports a character offset as the "field".
            formatted.append(
                {"location": "body", "field": "body", "message": "Request body is not valid JSON"}
            )
            continue
        formatted.append(
            {
                "location": str(loc[0]),
                # Whole-body rules (e.g. a cross-field check) have no field name.
                "field": ".".join(str(part) for part in loc[1:]) or str(loc[0]),
                "message": err["msg"].removeprefix("Value error, "),
            }
        )
    return formatted


def register_error_handlers(app: FastAPI) -> None:
    """Attach the handlers to the app (called once from main.py)."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default is 422; we use 400 Bad Request for all invalid input.
        return JSONResponse(
            status_code=400,
            content={"detail": "Validation failed", "errors": _format_validation_errors(exc)},
        )
