"""Exception classes for the LabelInn SDK."""

from typing import Any, Optional


class LabelInnError(Exception):
    """Base exception for all LabelInn API errors.

    Attributes:
        status: HTTP status code.
        code: Machine-readable error code (e.g., ``INVALID_PRINTER``).
        message: Human-readable error description.
        raw: The full parsed response body, if available.
    """

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        raw: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.raw = raw

    def __repr__(self) -> str:
        return f"LabelInnError(status={self.status}, code={self.code!r}, message={self.message!r})"


class RateLimitError(LabelInnError):
    """Raised when the API rate limit is exceeded (HTTP 429).

    Attributes:
        retry_after: Seconds to wait before retrying.
    """

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        retry_after: int,
        raw: Optional[Any] = None,
    ) -> None:
        super().__init__(status, code, message, raw)
        self.retry_after = retry_after

    def __repr__(self) -> str:
        return (
            f"RateLimitError(status={self.status}, retry_after={self.retry_after}s, "
            f"message={self.message!r})"
        )
