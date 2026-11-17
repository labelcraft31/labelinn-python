"""Client for the LabelInn local Edge API (``/local/v1/*``, port 6631).

Each PC running the LabelInn desktop app can serve this API. With TLS switched
on, the PC uses its own self-signed certificate; there is no CA to trust, so the
client PINS it: the SHA-256 of the certificate's DER bytes (lowercase hex) is
published as ``tlsSha256`` in ``~/.labelinn/edge.json`` and in the company's
device registry. The pin is checked right after the TLS handshake, before any
byte of the request is sent.

Example::

    from labelinn import LabelInnEdge

    edge = LabelInnEdge.from_descriptor()            # this PC
    remote = LabelInnEdge(host="192.168.1.40", token="...", tls_sha256="3f1c...e9")
    accepted = edge.print({"printerId": "usb_zebra_01", "payloadType": "zpl",
                           "payloadData": "^XA^XZ"})

Without a fingerprint (TLS off, older app versions) it speaks plain http.
Standard library only.
"""

import hashlib
import http.client
import json
import os
import re
import ssl
from typing import Any, Dict, Optional
from urllib.parse import quote, urlencode

DEFAULT_PORT = 6631


class LabelInnEdgeError(Exception):
    """The edge server answered with an error status."""

    def __init__(self, status: int, message: str, raw: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.raw = raw


class LabelInnEdgePinError(Exception):
    """The server certificate did not match the pin. Nothing was sent."""

    def __init__(self, expected: str, actual: str) -> None:
        super().__init__(
            f"Edge TLS certificate mismatch: expected sha256 {expected}, got {actual}. "
            "Refusing to send the request."
        )
        self.expected = expected
        self.actual = actual


def normalize_fingerprint(fp: Optional[str]) -> Optional[str]:
    """``AA:BB:..`` or ``aabb..`` -> ``aabb..`` (64 lowercase hex digits)."""
    if not fp:
        return None
    clean = re.sub(r"[^0-9a-fA-F]", "", str(fp)).lower()
    if len(clean) != 64:
        raise ValueError(
            f"tls_sha256 must be a SHA-256 hex fingerprint (64 hex digits), got {fp!r}")
    return clean


def certificate_fingerprint(der: bytes) -> str:
    """SHA-256 of a certificate's DER bytes, lowercase hex."""
    return hashlib.sha256(der).hexdigest()


def default_descriptor_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".labelinn", "edge.json")


def read_descriptor(path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Read ``~/.labelinn/edge.json``; ``None`` when it does not exist."""
    try:
        with open(path or default_descriptor_path(), "r", encoding="utf-8") as fh:
            data: Dict[str, Any] = json.load(fh)
            return data
    except FileNotFoundError:
        return None


class LabelInnEdge:
    """Local Edge API client with certificate pinning."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = DEFAULT_PORT,
        *,
        token: Optional[str] = None,
        tls_sha256: Optional[str] = None,
        scheme: Optional[str] = None,
        timeout: float = 30.0,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.token = token
        self.tls_sha256 = normalize_fingerprint(tls_sha256)
        self.scheme = scheme or ("https" if self.tls_sha256 else "http")
        if self.scheme not in ("http", "https"):
            raise ValueError(f"scheme must be http or https, got {self.scheme!r}")
        if self.scheme == "https" and not self.tls_sha256:
            raise ValueError(
                "https needs tls_sha256: the edge certificate is self-signed and is "
                "trusted only by its pinned fingerprint")
        self.timeout = timeout

    @classmethod
    def from_descriptor(
        cls, path: Optional[str] = None, *, host: Optional[str] = None,
        timeout: float = 30.0,
    ) -> "LabelInnEdge":
        """Build a client from ``~/.labelinn/edge.json``.

        ``scheme: "https"`` + ``tlsSha256`` -> pinned https; otherwise plain http.
        """
        d = read_descriptor(path)
        if d is None:
            raise FileNotFoundError(
                f"No edge descriptor at {path or default_descriptor_path()} - is the "
                "LabelInn desktop app running its edge server?")
        pin = d.get("tlsSha256")
        return cls(
            host or d.get("host") or "127.0.0.1",
            d.get("port") or DEFAULT_PORT,
            token=d.get("authToken"),
            tls_sha256=pin,
            scheme=(d.get("scheme") or "https") if pin else "http",
            timeout=timeout,
        )

    @property
    def base_url(self) -> str:
        return f"{self.scheme}://{self.host}:{self.port}"

    def _connect(self) -> http.client.HTTPConnection:
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        # The pin replaces CA and hostname checks on purpose.
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection(
            self.host, self.port, timeout=self.timeout, context=ctx)
        conn.connect()
        sock = conn.sock
        der = sock.getpeercert(binary_form=True) if sock is not None else None
        actual = certificate_fingerprint(der) if der else "(none)"
        if actual != self.tls_sha256:
            conn.close()
            raise LabelInnEdgePinError(self.tls_sha256 or "", actual)
        return conn

    def request(self, method: str, path: str, body: Optional[Any] = None) -> Any:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        payload: Optional[bytes] = None
        if body is not None and method != "GET":
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn = self._connect()
        try:
            conn.request(method, path, body=payload, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            ctype = resp.getheader("Content-Type") or ""
            status = resp.status
        finally:
            conn.close()
        data: Any = raw
        if "json" in ctype:
            try:
                data = json.loads(raw.decode("utf-8"))
            except ValueError:
                data = None
        if status < 200 or status >= 300:
            msg = f"HTTP {status}"
            if isinstance(data, dict) and data.get("error"):
                err = data["error"]
                msg = err if isinstance(err, str) else str(err.get("message", err))
            raise LabelInnEdgeError(status, msg, data)
        return data

    # ── Routes ──

    def health(self) -> Any:
        return self.request("GET", "/local/v1/health")

    def print(self, job: Dict[str, Any]) -> Any:
        """Submit a local job (202 + ``jobId``): ``printerId``, ``payloadType``
        (zpl/escLabel/tpcl/design), ``payloadData`` or ``designId`` +
        ``designDataRows``, ``copies``."""
        return self.request("POST", "/local/v1/print/jobs", job)

    def get_job(self, job_id: str) -> Any:
        return self.request("GET", f"/local/v1/jobs/{quote(job_id, safe='')}")

    def list_printers(self, *, include_peers: bool = True) -> Any:
        q = "" if include_peers else "?include_peers=false"
        return self.request("GET", f"/local/v1/fleet/printers{q}")

    def list_peers(self) -> Any:
        return self.request("GET", "/local/v1/fleet/peers")

    def start_discovery(self) -> Any:
        return self.request("POST", "/local/v1/fleet/discover")

    def get_discovery(self, session_id: str) -> Any:
        return self.request("GET", f"/local/v1/fleet/discover/{quote(session_id, safe='')}")

    def list_designs(self) -> Any:
        return self.request("GET", "/local/v1/designs")

    def get_design(self, design_id: str) -> Any:
        return self.request("GET", f"/local/v1/designs/{quote(design_id, safe='')}")

    def schedule_status(self) -> Any:
        return self.request("GET", "/local/v1/rules/schedule/status")

    def schedule_run_now(self) -> Any:
        return self.request("POST", "/local/v1/rules/schedule/run-now")

    def audit_recent(self, *, limit: Optional[int] = None, action: Optional[str] = None) -> Any:
        params = {k: v for k, v in {"limit": limit, "action": action}.items() if v is not None}
        q = f"?{urlencode(params)}" if params else ""
        return self.request("GET", f"/local/v1/audit/recent{q}")
