"""Safe error responses — never leak internal details to clients."""

from __future__ import annotations

GENERIC_INTERNAL_MESSAGE = "An internal error occurred. Please try again later."
GENERIC_AUTH_MESSAGE = "Authentication required."
GENERIC_FORBIDDEN_MESSAGE = "Access denied."
GENERIC_RATE_LIMIT_MESSAGE = "Too many requests. Please slow down."


def safe_client_message(exc: Exception, *, code: str = "INTERNAL") -> str:
    """Return a client-safe error message for the given exception."""
    if isinstance(exc, ValueError):
        return str(exc)
    # Known application errors with safe messages can be added here
    _ = code
    return GENERIC_INTERNAL_MESSAGE
