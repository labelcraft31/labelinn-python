"""Low-level HTTP transport for the LabelInn API."""

from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from labelinn.errors import LabelInnError, RateLimitError
from labelinn.version import __version__

BASE_URL = "https://labelinn.com/v1"
DEFAULT_TIMEOUT = 30
UPLOAD_PUT_TIMEOUT = 300  # UNIFIED PRINTERS R3: floor for the storage PUT (big files)


class ListResult(list):
    """A list response. ``pagination`` holds ``has_more`` / ``next_page_token``
    when the endpoint pages; pass the token back as ``page_token``."""

    pagination: Dict[str, Any]
    rate_limit: Dict[str, int]


class HttpClient:
    """Handles authenticated HTTP requests to the LabelInn API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": f"labelinn-python/{__version__}",
            }
        )

    def request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        raw_body: Optional[bytes] = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """Execute an API request and return the parsed response data.

        ``raw_body`` sends these exact bytes instead of serialising ``body`` —
        needed when the bytes are signed (signed workflow triggers).
        """
        url = f"{self.base_url}{path}"

        if params:
            # Filter out None values
            clean = {k: str(v) for k, v in params.items() if v is not None}
            if clean:
                url = f"{url}?{urlencode(clean)}"

        headers: Dict[str, str] = {}
        if idempotency_key:
            headers["X-Idempotency-Key"] = idempotency_key
        if extra_headers:
            headers.update(extra_headers)

        if raw_body is not None:
            response = self._session.request(
                method, url, data=raw_body, headers=headers, timeout=self.timeout,
            )
        else:
            response = self._session.request(
                method,
                url,
                json=body if body and method != "GET" else None,
                headers=headers,
                timeout=self.timeout,
            )

        # Parse rate limit headers
        rate_limit = {
            "limit": int(response.headers.get("x-ratelimit-limit", "0")),
            "remaining": int(response.headers.get("x-ratelimit-remaining", "0")),
            "reset": int(response.headers.get("x-ratelimit-reset", "0")),
        }

        try:
            data = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError):
            data = None

        if not response.ok:
            err = (data or {}).get("error", {})
            if response.status_code == 429:
                raise RateLimitError(
                    status=429,
                    code=err.get("code", "RATE_LIMIT_EXCEEDED"),
                    message=err.get("message", "Rate limit exceeded"),
                    retry_after=err.get("retry_after_seconds", rate_limit["reset"]),
                    raw=data,
                )
            raise LabelInnError(
                status=response.status_code,
                code=err.get("code", "API_ERROR"),
                message=err.get("message", f"HTTP {response.status_code}"),
                raw=data,
            )

        result = data.get("data", data) if isinstance(data, dict) else data
        if isinstance(result, list):
            # Still a plain list for 2.x callers, plus the page cursor the
            # API sends beside `data` (it used to be dropped on unwrap).
            result = ListResult(result)
            result.pagination = (data.get("pagination") if isinstance(data, dict) else None) or {}
            result.rate_limit = rate_limit
        if isinstance(result, dict):
            result["_rate_limit"] = rate_limit
            if data and isinstance(data, dict) and data.get("_idempotent"):
                result["_idempotent"] = True
        return result

    def send_signed_upload(
        self,
        url: str,
        data: bytes,
        headers: Dict[str, str],
        method: str = "PUT",
    ) -> None:
        """UNIFIED PRINTERS R3: send file bytes to a signed storage URL.

        Goes outside the API session on purpose: the signed URL is the
        credential, so neither the API key nor any other Authorization header
        may be sent (``auth`` is a no-op hook so ``~/.netrc`` cannot add one).
        Exactly ``headers`` are sent, as returned by ``POST /print/uploads``.
        """
        response = requests.request(
            method,
            url,
            data=data,
            headers=dict(headers),
            auth=lambda r: r,
            timeout=max(self.timeout, UPLOAD_PUT_TIMEOUT),
        )
        if not response.ok:
            raise LabelInnError(
                status=response.status_code,
                code="UPLOAD_FAILED",
                message=f"Uploading the file to storage failed (HTTP {response.status_code})",
                raw=getattr(response, "text", None),
            )

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("GET", path, params=params)

    def post(
        self,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        return self.request("POST", path, body=body, idempotency_key=idempotency_key)

    def put(self, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("PUT", path, body=body)

    def patch(self, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("PATCH", path, body=body)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)
