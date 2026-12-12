"""Reusable error-response descriptions for the OpenAPI document.

Passing these to a route's `responses=` makes Swagger UI show the status code,
what causes it, and an example body, so API users can see every error up front.
"""
from . import schemas


def _error(description: str, example: dict) -> dict:
    return {
        "model": schemas.ErrorResponse,
        "description": description,
        "content": {"application/json": {"example": example}},
    }


BAD_REQUEST = _error(
    "Invalid input: missing or malformed field, bad query parameter, malformed JSON, "
    "or a reference to an id that does not exist.",
    {
        "detail": "Validation failed",
        "errors": [{"location": "body", "field": "title", "message": "Field required"}],
    },
)


def not_found(resource: str) -> dict:
    """404 response description for a resource type, e.g. not_found("Recipe")."""
    return _error(f"{resource} not found.", {"detail": f"{resource} with id 99 not found"})


def conflict(example_message: str) -> dict:
    """409 response description with a route-specific example message."""
    return _error("The request conflicts with existing data.", {"detail": example_message})
