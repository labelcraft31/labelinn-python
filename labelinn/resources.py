"""API resource classes for LabelInn."""

import base64  # UNIFIED PRINTERS R3
import hashlib
import hmac
import json
import os  # UNIFIED PRINTERS R3
from typing import Any, Dict, List, Optional, Union
from urllib.parse import quote

from labelinn.errors import LabelInnError  # UNIFIED PRINTERS R3
from labelinn.http_client import HttpClient


#: Valid ``office["fill_order"]`` values: the order labels are laid onto a
#: sheet's cells (corner and direction). The server default is ``"top_left_lr"``.
OFFICE_FILL_ORDERS = ("top_left_lr", "top_right_rl", "bottom_left_lr", "bottom_right_rl")


def _seg(value: Any) -> str:
    """Encode one URL path segment."""
    return quote(str(value), safe="")


class PrintResource:
    """Print job operations.

    Example::

        job = client.print.create(
            printer_id="prt_abc123",
            payload_type="template",
            design_id="dsg_shipping",
            data={"barcode": "TR123"},
        )
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self,
        *,
        printer_id: str,
        payload_type: str,
        payload_data: Optional[str] = None,
        image_url: Optional[str] = None,
        design_id: Optional[str] = None,
        data: Optional[Union[Dict[str, str], List[Dict[str, str]]]] = None,
        job_name: Optional[str] = None,
        copies: Optional[int] = None,
        media_width_mm: Optional[float] = None,
        media_height_mm: Optional[float] = None,
        idempotency_key: Optional[str] = None,
        office: Optional[Dict[str, Any]] = None,  # UNIFIED PRINTERS
        upload_id: Optional[str] = None,  # UNIFIED PRINTERS R3
    ) -> Any:
        """Submit a print job.

        Args:
            printer_id: Target printer ID.
            payload_type: One of ``"zpl"``, ``"image"``, or ``"template"``.
            payload_data: Raw ZPL string or base64 image data.
            image_url: HTTPS URL to an image (for ``payload_type="image"``).
                UNIFIED PRINTERS: on an office printer whose
                ``office.payload_types`` includes ``"image"``, the image may
                also be a PDF; without ``media_width_mm``/``media_height_mm``
                it prints one full page per image / PDF page (fitted).
            design_id: Template design ID (for ``payload_type="template"``).
            data: Variable values to fill into the template.
            job_name: Human-readable job label.
            copies: Number of copies (1–1000).
            media_width_mm: Label width override in millimetres.
            media_height_mm: Label height override in millimetres.
            idempotency_key: Unique key to prevent duplicate prints.
            office: UNIFIED PRINTERS: sheet options for an office (A4/Letter)
                printer: ``{"sheet": "a4-21"}`` (or ``"a4-1"`` full page,
                ``"us-1"``, ``"us-30"``), or ``{"grid": {"cols", "rows",
                "label_width_mm", "label_height_mm", "left_mm"?, "top_mm"?,
                "h_gap_mm"?, "v_gap_mm"?}}``, plus ``paper`` (a4/letter/a5/legal),
                ``start_at`` (1-based first cell), ``collate`` (bool), ``color``
                (color/grayscale/black_white) and ``fill_order`` (one of
                :data:`labelinn.resources.OFFICE_FILL_ORDERS`; default
                ``"top_left_lr"``). Refused on a label printer with
                ``OFFICE_OPTIONS_FOR_LABEL_PRINTER``. ZPL to an office printer
                is refused with ``OFFICE_PRINTER_NEEDS_DESIGN``; ZPL to an
                ESC/POS, Phomemo, DYMO or Brother QL printer with
                ``PRINTER_LANGUAGE_MISMATCH``; so is a bare ``image`` to an
                Epson colour printer (send a ``template``).
            upload_id: UNIFIED PRINTERS R3: a file sent through
                :meth:`create_upload` / :meth:`upload_file` (for
                ``payload_type="image"``), instead of ``payload_data`` /
                ``image_url``. ``image_url`` itself accepts files up to 25 MB
                (the API stages anything over 500 KB).

        Returns:
            The created print job object (UNIFIED PRINTERS R3: may include
            ``upload_id``, ``file_size_bytes``, ``file_kind``,
            ``failure_code``, ``requeue_count``, ``receipt_fit``).
        """
        body: Dict[str, Any] = {
            "printer_id": printer_id,
            "payload_type": payload_type,
        }
        if payload_data is not None:
            body["payload_data"] = payload_data
        if image_url is not None:
            body["image_url"] = image_url
        if design_id is not None:
            body["design_id"] = design_id
        if data is not None:
            body["data"] = data
        if job_name is not None:
            body["job_name"] = job_name
        if copies is not None:
            body["copies"] = copies
        if media_width_mm is not None:
            body["media_width_mm"] = media_width_mm
        if media_height_mm is not None:
            body["media_height_mm"] = media_height_mm
        if office is not None:  # UNIFIED PRINTERS
            body["office"] = office
        if upload_id is not None:  # UNIFIED PRINTERS R3
            body["upload_id"] = upload_id
        return self._http.post("/print/jobs", body, idempotency_key=idempotency_key)

    def list(
        self,
        *,
        status: Optional[str] = None,
        printer_id: Optional[str] = None,
        limit: Optional[int] = None,
        page_token: Optional[str] = None,
    ) -> Any:
        """List print jobs with optional filters."""
        params: Dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if printer_id is not None:
            params["printer_id"] = printer_id
        if limit is not None:
            params["limit"] = limit
        if page_token is not None:
            params["page_token"] = page_token
        return self._http.get("/print/jobs", params=params)

    def get(self, job_id: str) -> Any:
        """Get a single print job by ID."""
        return self._http.get(f"/print/jobs/{job_id}")

    def cancel(self, job_id: str) -> Any:
        """Cancel a queued print job."""
        return self._http.delete(f"/print/jobs/{job_id}")

    def reprint(self, job_id: str, **overrides: Any) -> Any:
        """Reprint a previous job, optionally overriding fields.

        Overrides: ``printer_id``, ``copies``, ``data``, ``media_width_mm``,
        ``media_height_mm``. Rows of a completed job are read back from its
        audit record by the server, so ``data`` is not needed to repeat them.
        """
        return self._http.post(f"/print/jobs/{job_id}/reprint", overrides or None)

    def retry(self, job_id: str, *, printer_id: Optional[str] = None) -> Any:
        """Retry a failed job (creates a new job from the original).

        Args:
            job_id: The failed job ID.
            printer_id: Optional override printer.
        """
        body: Dict[str, Any] = {}
        if printer_id is not None:
            body["printer_id"] = printer_id
        return self._http.post(f"/print/jobs/{job_id}/retry", body or None)

    def batch(self, jobs: List[Dict[str, Any]]) -> Any:
        """Submit up to 100 print jobs in a single request.

        Args:
            jobs: Array of job parameter dicts.
        """
        return self._http.post("/print/batch", {"jobs": jobs})

    # ── UNIFIED PRINTERS R3: large files (PDF / images up to 25 MB) ──

    def create_upload(
        self,
        content_type: str,
        size_bytes: int,
        sha256: str,
        file_name: Optional[str] = None,
    ) -> Any:
        """UNIFIED PRINTERS R3: reserve an upload slot (``POST /print/uploads``).

        Returns ``{upload_id, upload_url, method, headers, expires_at,
        max_bytes, max_pdf_pages, delete_after}``. ``upload_url`` is None with
        a test key (nothing is written).
        """
        body: Dict[str, Any] = {
            "content_type": content_type,
            "size_bytes": size_bytes,
            "sha256": sha256,
        }
        if file_name:
            body["file_name"] = file_name
        return self._http.post("/print/uploads", body)

    def get_upload(self, upload_id: str) -> Any:
        """UNIFIED PRINTERS R3: read an upload (``status`` "pending" | "ready")."""
        return self._http.get(f"/print/uploads/{_seg(upload_id)}")

    def upload_file(
        self,
        data: bytes,
        content_type: Optional[str] = None,
        file_name: Optional[str] = None,
    ) -> str:
        """UNIFIED PRINTERS R3: upload a file and return its ``upload_id``.

        The content type is read from the first bytes when not given. The bytes
        are PUT to the signed storage URL with exactly the returned headers and
        no Authorization header. Files over 25 MB are refused before any request.
        """
        raw = bytes(data)
        if not raw:
            raise LabelInnError(status=0, code="INVALID_FIELD", message="The file is empty")
        if len(raw) > MAX_UPLOAD_BYTES:
            raise LabelInnError(
                status=413,
                code="PAYLOAD_TOO_LARGE",
                message=(
                    f"The file is {len(raw)} bytes; a print upload is at most "
                    f"{MAX_UPLOAD_BYTES} bytes (25 MB). Split the PDF into smaller jobs."
                ),
            )
        ct = content_type or sniff_content_type(raw)
        if not ct:
            raise LabelInnError(
                status=415,
                code="UNSUPPORTED_MEDIA_TYPE",
                message=(
                    "Could not tell the file type from its bytes; pass content_type "
                    "(application/pdf, image/png, image/jpeg, image/gif, image/bmp, "
                    "image/webp or image/tiff)"
                ),
            )
        digest = hashlib.sha256(raw).hexdigest()
        slot = self.create_upload(ct, len(raw), digest, file_name)
        if slot.get("upload_url"):
            self._http.send_signed_upload(
                slot["upload_url"], raw, slot.get("headers") or {}, slot.get("method") or "PUT",
            )
        return slot["upload_id"]

    def print_file(
        self,
        printer_id: str,
        file: Union[bytes, bytearray, memoryview, str, os.PathLike],
        *,
        content_type: Optional[str] = None,
        file_name: Optional[str] = None,
        job_name: Optional[str] = None,
        copies: Optional[int] = None,
        media_width_mm: Optional[float] = None,
        media_height_mm: Optional[float] = None,
        office: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        """UNIFIED PRINTERS R3: print a PDF or image file (bytes or a path).

        Small files (base64 at most 500 KB) go inline as ``payload_data``,
        exactly like ``create(payload_type="image", payload_data=...)``; larger
        ones (up to 25 MB) are uploaded first and printed by ``upload_id``.
        """
        if isinstance(file, (str, os.PathLike)):
            with open(file, "rb") as fh:
                raw = fh.read()
            if not file_name:
                file_name = os.path.basename(os.fspath(file))
        else:
            raw = bytes(file)
        common: Dict[str, Any] = {
            "printer_id": printer_id,
            "payload_type": "image",
            "job_name": job_name,
            "copies": copies,
            "media_width_mm": media_width_mm,
            "media_height_mm": media_height_mm,
            "office": office,
            "idempotency_key": idempotency_key,
        }
        if _base64_len(len(raw)) <= INLINE_MAX_BASE64:
            return self.create(payload_data=base64.b64encode(raw).decode("ascii"), **common)
        upload_id = self.upload_file(raw, content_type, file_name)
        return self.create(upload_id=upload_id, **common)


# ── UNIFIED PRINTERS R3: file helpers ──

INLINE_MAX_BASE64 = 500 * 1024
"""UNIFIED PRINTERS R3: inline ``payload_data`` cap (base64 characters)."""

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
"""UNIFIED PRINTERS R3: largest file ``POST /print/uploads`` accepts (25 MB)."""


def _base64_len(n: int) -> int:
    """UNIFIED PRINTERS R3: length of the base64 text for ``n`` bytes."""
    return -(-n // 3) * 4


def sniff_content_type(b: bytes) -> Optional[str]:
    """UNIFIED PRINTERS R3: content type from magic bytes, or None.

    Same checks, same order as the API's ``sniffKind()``.
    """
    if not b or len(b) < 4:
        return None
    if b[:5] == b"%PDF-":
        return "application/pdf"
    if b[:4] == b"\x89PNG":
        return "image/png"
    if b[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if b[:3] == b"GIF":
        return "image/gif"
    if b[:2] == b"BM":
        return "image/bmp"
    if len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    if b[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    return None


class FleetGroupsResource:
    """Printer group management."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, *, name: str, printer_ids: Optional[List[str]] = None, **params: Any) -> Any:
        """Create a printer group."""
        body: Dict[str, Any] = {"name": name}
        if printer_ids is not None:
            body["printer_ids"] = printer_ids
        body.update(params)
        return self._http.post("/fleet/groups", body)

    def list(self, **params: Any) -> Any:
        """List all printer groups."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/fleet/groups", params=clean or None)

    def get(self, group_id: str) -> Any:
        """Get a specific group by ID."""
        return self._http.get(f"/fleet/groups/{group_id}")

    def update(self, group_id: str, **params: Any) -> Any:
        """Update a printer group."""
        return self._http.put(f"/fleet/groups/{group_id}", params)

    def delete(self, group_id: str) -> Any:
        """Delete a printer group."""
        return self._http.delete(f"/fleet/groups/{group_id}")


class FleetResource:
    """Printer fleet management.

    Example::

        printers = client.fleet.list(status="online")
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.groups = FleetGroupsResource(http)

    def list(
        self,
        *,
        status: Optional[str] = None,
        type: Optional[str] = None,
        connection: Optional[str] = None,
        limit: Optional[int] = None,
        page_token: Optional[str] = None,
        family: Optional[str] = None,  # UNIFIED PRINTERS
        kind: Optional[str] = None,  # UNIFIED PRINTERS
    ) -> Any:
        """List all printers with optional filters.

        UNIFIED PRINTERS: ``family`` is ``"label"`` or ``"office"``; ``kind`` is
        ``"label"``, ``"receipt"``, ``"color"`` or ``"office"``. Each printer
        carries ``kind``, ``family`` / ``printer_family`` and ``office`` (None
        for label printers; for office printers it includes ``payload_types``:
        ``["template"]`` or ``["template", "image"]``).

        UNIFIED PRINTERS R3: receipt printers also carry ``receipt_roll_mm``
        (58, 80 or None when unknown) and ``receipt_printable_mm`` (48 or 72).
        """
        params: Dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if type is not None:
            params["type"] = type
        if connection is not None:
            params["connection"] = connection
        if family is not None:  # UNIFIED PRINTERS
            params["family"] = family
        if kind is not None:  # UNIFIED PRINTERS
            params["kind"] = kind
        if limit is not None:
            params["limit"] = limit
        if page_token is not None:
            params["page_token"] = page_token
        return self._http.get("/fleet/printers", params=params)

    def supply_alerts(
        self,
        *,
        state: Optional[str] = None,
        printer_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Any:
        """Labels or ribbon running low or out, across the fleet."""
        return self._http.get("/fleet/supply-alerts", params={
            "state": state, "printer_id": printer_id, "limit": limit,
        })

    def get(self, printer_id: str) -> Any:
        """Get printer details and telemetry."""
        return self._http.get(f"/fleet/printers/{printer_id}")

    def status(self, printer_id: str) -> Any:
        """Get lightweight printer status snapshot."""
        return self._http.get(f"/fleet/printers/{printer_id}/status")

    def update(self, printer_id: str, **params: Any) -> Any:
        """Update a printer. Only the fields you pass change.

        Args:
            printer_id: Printer ID.
            name: New display name.
            metadata: Key-value metadata dict.
            allowed_user_ids: Who may print on it (``[]`` = every member).
            site_id: Site it stands in (``None`` unassigns).
            is_hidden: Hide it from pickers.
            is_locked: Lock it; needs ``lock_reason``.
            lock_reason: Text shown to operators.
        """
        return self._http.put(f"/fleet/printers/{printer_id}", params)

    def command(
        self,
        printer_id: str,
        command: str,
        *,
        args: Optional[Dict[str, Any]] = None,
        wait: Optional[bool] = None,
        timeout_ms: Optional[int] = None,
    ) -> Any:
        """Send a control command to an online printer and get its answer.

        ``command`` is one of STATUS, FEED, CALIBRATE, RESET, PAUSE, RESUME,
        TEST_PRINT, WRITE_CONFIG, CANCEL_ALL, IDENTIFY, SET_MEDIA, RAW. When the
        device has not answered (or ``wait=False``) the result has
        ``status`` queued/pending and a ``poll_url``; use :meth:`get_command`.
        """
        body: Dict[str, Any] = {"command": command}
        if args is not None:
            body["args"] = args
        if wait is not None:
            body["wait"] = wait
        if timeout_ms is not None:
            body["timeout_ms"] = timeout_ms
        return self._http.post(f"/fleet/printers/{_seg(printer_id)}/command", body)

    def get_command(self, printer_id: str, command_id: str) -> Any:
        """Read a command's result."""
        return self._http.get(
            f"/fleet/printers/{_seg(printer_id)}/commands/{_seg(command_id)}")

    def identify(self, printer_id: str) -> Any:
        """Flash/beep a printer to identify it physically."""
        return self._http.post(f"/fleet/printers/{printer_id}/identify")

    def set_media(
        self,
        printer_id: str,
        *,
        width_mm: float,
        height_mm: float,
        media_type: Optional[str] = None,
        gap_mm: Optional[float] = None,
    ) -> Any:
        """Set media definition on a printer.

        Args:
            printer_id: Printer ID.
            width_mm: Label width in millimetres.
            height_mm: Label height in millimetres.
            media_type: Media type (e.g. ``"gap"``, ``"continuous"``).
            gap_mm: Gap/mark distance in millimetres.
        """
        body: Dict[str, Any] = {"width_mm": width_mm, "height_mm": height_mm}
        if media_type is not None:
            body["media_type"] = media_type
        if gap_mm is not None:
            body["gap_mm"] = gap_mm
        return self._http.put(f"/fleet/printers/{printer_id}/media", body)

    # ── Discovery ──

    def start_discovery(self, *, device_id: Optional[str] = None) -> Any:
        """Start a printer auto-discovery session.

        A device running the LabelInn desktop app will scan for USB,
        network, and Bluetooth printers.

        Args:
            device_id: Target a specific device (optional).
        """
        body: Dict[str, Any] = {}
        if device_id is not None:
            body["device_id"] = device_id
        return self._http.post("/fleet/discover", body or None)

    def get_discovery_status(self, session_id: str) -> Any:
        """Poll a discovery session for results.

        Args:
            session_id: Session ID from start_discovery.
        """
        return self._http.get(f"/fleet/discover/{session_id}")

    def add_discovered_printer(
        self, session_id: str, *, address: str, name: Optional[str] = None
    ) -> Any:
        """Add a discovered printer to your fleet.

        Args:
            session_id: Discovery session ID.
            address: Printer address from discovery results.
            name: Custom display name (optional).
        """
        body: Dict[str, Any] = {"address": address}
        if name is not None:
            body["name"] = name
        return self._http.post(f"/fleet/discover/{session_id}/add", body)


class DesignsResource:
    """Label design and template management.

    Example::

        designs = client.designs.list()
        variables = client.designs.list_variables("dsg_abc123")
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self, **params: Any) -> Any:
        """List all designs."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/designs", params=clean or None)

    def get(self, design_id: str) -> Any:
        """Get design with all elements."""
        return self._http.get(f"/designs/{design_id}")

    def create(self, **params: Any) -> Any:
        """Create a new design."""
        return self._http.post("/designs", params)

    def update(self, design_id: str, **params: Any) -> Any:
        """Update design metadata."""
        return self._http.put(f"/designs/{design_id}", params)

    def delete(self, design_id: str) -> Any:
        """Delete a design."""
        return self._http.delete(f"/designs/{design_id}")

    # ── Elements ──

    def list_elements(self, design_id: str) -> Any:
        """List elements in a design."""
        return self._http.get(f"/designs/{design_id}/elements")

    def add_element(self, design_id: str, **params: Any) -> Any:
        """Add an element to a design."""
        return self._http.post(f"/designs/{design_id}/elements", params)

    def update_element(self, design_id: str, element_id: str, **params: Any) -> Any:
        """Update a specific element."""
        return self._http.patch(f"/designs/{design_id}/elements/{element_id}", params)

    def delete_element(self, design_id: str, element_id: str) -> Any:
        """Delete an element from a design."""
        return self._http.delete(f"/designs/{design_id}/elements/{element_id}")

    # ── Variables & Actions ──

    def list_variables(self, design_id: str) -> Any:
        """Extract template variables from a design."""
        return self._http.get(f"/designs/{design_id}/variables")

    def clone(self, design_id: str) -> Any:
        """Clone a design."""
        return self._http.post(f"/designs/{design_id}/clone")

    def render(self, design_id: str, **params: Any) -> Any:
        """Queue a preview render."""
        return self._http.post(f"/designs/{design_id}/render", params or None)

    def print(
        self,
        design_id: str,
        *,
        printer_id: str,
        data: Optional[Union[Dict[str, str], List[Dict[str, str]]]] = None,
        copies: Optional[int] = None,
        office: Optional[Dict[str, Any]] = None,  # UNIFIED PRINTERS
    ) -> Any:
        """Print a design directly with variable data.

        Args:
            design_id: The design/template to print.
            printer_id: Target printer ID.
            data: Variable values to fill.
            copies: Number of copies.
            office: UNIFIED PRINTERS: sheet options when ``printer_id`` is an
                office printer (same shape as :meth:`PrintResource.create`).
        """
        body: Dict[str, Any] = {"printer_id": printer_id}
        if data is not None:
            body["data"] = data
        if copies is not None:
            body["copies"] = copies
        if office is not None:  # UNIFIED PRINTERS
            body["office"] = office
        return self._http.post(f"/designs/{design_id}/print", body)

    def revisions(self, design_id: str, *, limit: Optional[int] = None) -> Any:
        params: Dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        return self._http.get(f"/designs/{design_id}/revisions", params=params or None)

    # ── Publish & Snapshots ──

    def publish(self, design_id: str, **params: Any) -> Any:
        """Publish a design version."""
        return self._http.post(f"/designs/{design_id}/publish", params or None)

    def list_snapshots(self, design_id: str, *, limit: Optional[int] = None) -> Any:
        """List published snapshots of a design."""
        params: Dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        return self._http.get(f"/designs/{design_id}/snapshots", params=params or None)

    def get_snapshot(self, design_id: str, snapshot_id: str) -> Any:
        """Get a specific snapshot."""
        return self._http.get(f"/designs/{design_id}/snapshots/{snapshot_id}")

    # ── Pages (multi-page labels) ──

    def list_pages(self, design_id: str) -> Any:
        """List pages in a multi-page design."""
        return self._http.get(f"/designs/{design_id}/pages")

    def list_page_elements(self, design_id: str, page_id: str) -> Any:
        """List elements on a specific page."""
        return self._http.get(f"/designs/{design_id}/pages/{page_id}/elements")

    def add_page_element(self, design_id: str, page_id: str, **params: Any) -> Any:
        """Add an element to a specific page."""
        return self._http.post(f"/designs/{design_id}/pages/{page_id}/elements", params)

    def update_page_element(self, design_id: str, page_id: str, element_id: str, **params: Any) -> Any:
        """Update an element on a specific page."""
        return self._http.patch(f"/designs/{design_id}/pages/{page_id}/elements/{element_id}", params)

    def replace_page_element(self, design_id: str, page_id: str, element_id: str, **params: Any) -> Any:
        """Replace an element on a specific page (PUT — every field you omit is reset)."""
        return self._http.put(f"/designs/{design_id}/pages/{page_id}/elements/{element_id}", params)

    def render_status(self, render_id: str) -> Any:
        """Poll an async render started by :meth:`render`."""
        return self._http.get(f"/designs/renders/{render_id}")

    def delete_page_element(self, design_id: str, page_id: str, element_id: str) -> Any:
        """Delete an element from a specific page."""
        return self._http.delete(f"/designs/{design_id}/pages/{page_id}/elements/{element_id}")


class WebhooksResource:
    """Webhook subscription management.

    Example::

        webhook = client.webhooks.create(
            url="https://example.com/hook",
            events=["print.job.completed"],
        )
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self,
        *,
        url: str,
        events: List[str],
        description: Optional[str] = None,
    ) -> Any:
        """Subscribe to events.

        Args:
            url: HTTPS endpoint to receive webhook payloads.
            events: List of event types to subscribe to.
            description: Optional human-readable description.
        """
        body: Dict[str, Any] = {"url": url, "events": events}
        if description is not None:
            body["description"] = description
        return self._http.post("/webhooks", body)

    def list(self) -> Any:
        """List all webhook subscriptions."""
        return self._http.get("/webhooks")

    def delete(self, webhook_id: str) -> Any:
        """Delete a webhook subscription."""
        return self._http.delete(f"/webhooks/{webhook_id}")

    def test(self, webhook_id: str) -> Any:
        """Send a test ping to a webhook endpoint."""
        return self._http.post(f"/webhooks/{webhook_id}/test")

    def update(
        self,
        webhook_id: str,
        *,
        url: Optional[str] = None,
        events: Optional[List[str]] = None,
        description: Optional[str] = None,
        enabled: Optional[bool] = None,
    ) -> Any:
        """Update a webhook subscription.

        Args:
            webhook_id: Webhook ID.
            url: New endpoint URL.
            events: Updated event types list.
            description: Updated description.
            enabled: Enable or disable the webhook.
        """
        body: Dict[str, Any] = {}
        if url is not None:
            body["url"] = url
        if events is not None:
            body["events"] = events
        if description is not None:
            body["description"] = description
        if enabled is not None:
            body["enabled"] = enabled
        return self._http.put(f"/webhooks/{webhook_id}", body)

    def deliveries(self, webhook_id: str, *, limit: Optional[int] = None) -> Any:
        """List recent delivery attempts for a webhook.

        Args:
            webhook_id: Webhook ID.
            limit: Max deliveries to return.
        """
        params: Dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        return self._http.get(f"/webhooks/{webhook_id}/deliveries", params=params or None)

    def get(self, webhook_id: str) -> Any:
        """Get a single webhook by ID."""
        return self._http.get(f"/webhooks/{webhook_id}")

    def events(self) -> Any:
        """List all available webhook event types."""
        return self._http.get("/webhooks/events")


class ConnectResource:
    """Data Connect — enterprise data ingestion (SAP, Oracle, CSV, XML, JSON).

    Example::

        result = client.connect.ingest(
            payload='<Orders><Order>...</Order></Orders>',
            format='xml',
        )

        sources = client.connect.list_sources()
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.custom = CustomConnectionsResource(http)
        """Customer-built API connections (``/connect/custom``)."""

    def ingest(
        self,
        *,
        payload: str,
        source_id: Optional[str] = None,
        format: Optional[str] = None,
        name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Push data in any format (XML, CSV, JSON).

        Args:
            payload: Raw data string.
            source_id: Existing connector source ID.
            format: Format hint (xml, csv, json, ndjson, tsv).
            name: Name for auto-created source.
            config: Parser-specific configuration.
        """
        body: Dict[str, Any] = {"payload": payload}
        if source_id is not None:
            body["source_id"] = source_id
        if format is not None:
            body["format"] = format
        if name is not None:
            body["name"] = name
        if config is not None:
            body["config"] = config
        return self._http.post("/connect/ingest", body)

    def test_parse(
        self,
        *,
        payload: str,
        format: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Parse data without storing (dry run)."""
        body: Dict[str, Any] = {"payload": payload}
        if format is not None:
            body["format"] = format
        if config is not None:
            body["config"] = config
        return self._http.post("/connect/test-parse", body)

    def create_source(
        self,
        *,
        name: str,
        description: Optional[str] = None,
        format: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Create a connector source."""
        body: Dict[str, Any] = {"name": name}
        if description is not None:
            body["description"] = description
        if format is not None:
            body["format"] = format
        if config is not None:
            body["config"] = config
        return self._http.post("/connect/sources", body)

    def list_sources(self, *, limit: Optional[int] = None, page_token: Optional[str] = None) -> Any:
        """List all connector sources."""
        params: Dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if page_token is not None:
            params["page_token"] = page_token
        return self._http.get("/connect/sources", params=params or None)

    def get_source(self, source_id: str) -> Any:
        """Get a connector source by ID."""
        return self._http.get(f"/connect/sources/{source_id}")

    def update_source(self, source_id: str, **kwargs: Any) -> Any:
        """Update a connector source."""
        return self._http.put(f"/connect/sources/{source_id}", kwargs)

    def delete_source(self, source_id: str) -> Any:
        """Delete (deactivate) a connector source."""
        return self._http.delete(f"/connect/sources/{source_id}")

    def list_records(
        self, source_id: str, *, limit: Optional[int] = None, page_token: Optional[str] = None, ingest_id: Optional[str] = None
    ) -> Any:
        """Get records from a connector source."""
        params: Dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if page_token is not None:
            params["page_token"] = page_token
        if ingest_id is not None:
            params["ingest_id"] = ingest_id
        return self._http.get(f"/connect/sources/{source_id}/records", params=params or None)

    def get_schema(self, source_id: str) -> Any:
        """Get discovered schema for a connector source."""
        return self._http.get(f"/connect/sources/{source_id}/schema")

    def get_mappings(self, source_id: str) -> Any:
        """Get field mappings."""
        return self._http.get(f"/connect/sources/{source_id}/mappings")

    def update_mappings(self, source_id: str, *, mappings: Dict[str, str]) -> Any:
        """Set field→label mappings."""
        return self._http.put(f"/connect/sources/{source_id}/mappings", {"mappings": mappings})

    def print(self, source_id: str, *, printer_id: str, design_id: str, **kwargs: Any) -> Any:
        """Print labels from connector data.

        Extra fields: ``record_ids``, ``ingest_id``, ``row_start``, ``row_end``,
        ``row_count``, ``copies``, ``field_mappings``.
        """
        body: Dict[str, Any] = {"printer_id": printer_id, "design_id": design_id, **kwargs}
        return self._http.post(f"/connect/sources/{source_id}/print", body)

    def print_design(self, *, printer_id: str, design_id: str, **kwargs: Any) -> Any:
        """``POST /connect/print`` — print a design from its data source.

        ``source_id`` is optional: without it, the source the design is bound to
        is used. Same row selection fields as :meth:`print`.
        """
        body: Dict[str, Any] = {"printer_id": printer_id, "design_id": design_id, **kwargs}
        return self._http.post("/connect/print", body)


class CustomConnectionsResource:
    """Customer-built API connections (``/connect/custom``).

    Credential values are write-only; responses only list their names.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> Any:
        return self._http.get("/connect/custom")

    def create(self, **params: Any) -> Any:
        """Create: ``name``, ``kind`` (marketplace/cargo/generic), ``baseUrl``,
        ``manifest``, ``credentials``, optional ``description``."""
        return self._http.post("/connect/custom", params)

    def get(self, connection_id: str) -> Any:
        return self._http.get(f"/connect/custom/{_seg(connection_id)}")

    def update(self, connection_id: str, **params: Any) -> Any:
        """Partial update; pass ``credentials`` only to replace them."""
        return self._http.put(f"/connect/custom/{_seg(connection_id)}", params)

    def delete(self, connection_id: str) -> Any:
        return self._http.delete(f"/connect/custom/{_seg(connection_id)}")

    def test(self, connection_id: str, **params: Any) -> Any:
        """Test one operation: ``operationId``, ``live``, ``input``."""
        return self._http.post(f"/connect/custom/{_seg(connection_id)}/test", params)

    def execute(self, connection_id: str, *, operation_id: str, **params: Any) -> Any:
        """Run an operation. Side-effect operations need
        ``confirmSideEffect=True`` and an ``idempotencyKey`` unless ``dryRun``."""
        body: Dict[str, Any] = {"operationId": operation_id, **params}
        return self._http.post(f"/connect/custom/{_seg(connection_id)}/execute", body)


class PassportResource:
    """EU Digital Product Passports (``/passport``)."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def register(self, **params: Any) -> Any:
        """Register a passport for one item."""
        return self._http.post("/passport", params)

    def update(self, **params: Any) -> Any:
        """Push live data: ``gtin``/``serial`` or ``digital_link``, ``fields``
        (list of ``{"key", "value"}``), optional ``measured_at``."""
        return self._http.post("/passport/update", params)

    def update_batch(self, updates: List[Dict[str, Any]]) -> Any:
        """Up to 500 updates in one call."""
        return self._http.post("/passport/update/batch", {"updates": updates})

    def reserve_identifiers(self, **params: Any) -> Any:
        return self._http.post("/passport/identifiers", params)

    def link_succession(self, **params: Any) -> Any:
        return self._http.post("/passport/succession", params)

    def set_page(self, **params: Any) -> Any:
        """Design the hosted page for a GTIN (``gtin``, ``page_layout``,
        ``brand``, ``static_fields``, ...)."""
        return self._http.post("/passport/page", params)

    def generate_page(self, **params: Any) -> Any:
        """Generate a page layout with AI (not saved)."""
        return self._http.post("/passport/page/ai", params or None)

    def resolve(self, path: str) -> Any:
        """Resolve a GS1 Digital Link path (``01/<gtin>/21/<serial>``) as JSON."""
        clean = "/".join(_seg(p) for p in str(path).strip("/").split("/"))
        return self._http.get(f"/passport/resolve/{clean}", params={"format": "json"})


class LabelsResource:
    """GHS chemical label preview (no print)."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def preview(self, *, data: Dict[str, Any], **params: Any) -> Any:
        """Resolve a raw chemical row: ``strict_level``, ``source_id``, ``transform``."""
        return self._http.post("/labels/preview", {"data": data, **params})


class UfiResource:
    """UFI (Unique Formula Identifier) generate / decode."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def generate(self, *, vat: str, formulation_number: int,
                 country_code: Optional[str] = None) -> Any:
        body: Dict[str, Any] = {"vat": vat, "formulationNumber": formulation_number}
        if country_code is not None:
            body["countryCode"] = country_code
        return self._http.post("/ufi/generate", body)

    def decode(self, ufi: str) -> Any:
        return self._http.post("/ufi/decode", {"ufi": ufi})


class RelayResource:
    """Edge-to-cloud relay status."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def status(self) -> Any:
        return self._http.get("/relay/status")


# ─── Resource: Render-as-a-Service ─────────────────────────────

class RenderResource:
    """Cloud label rendering without a local printer."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, **params: Any) -> Any:
        """Render a label to image."""
        return self._http.post("/render", params)

    def html(self, **params: Any) -> Any:
        """Render HTML content to image."""
        return self._http.post("/render/html", params)

    def get(self, render_id: str) -> Any:
        """Get render job status."""
        return self._http.get(f"/render/{render_id}")

    def get_image(self, render_id: str) -> Any:
        """Get the rendered image."""
        return self._http.get(f"/render/{render_id}/image")


# ─── Resource: Rules Engine ────────────────────────────────────

class RulesResource:
    """No-code automation rules."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, **params: Any) -> Any:
        """Create a rule."""
        return self._http.post("/rules", params)

    def list(self, **params: Any) -> Any:
        """List rules."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/rules", params=clean or None)

    def get(self, rule_id: str) -> Any:
        """Get a rule by ID."""
        return self._http.get(f"/rules/{rule_id}")

    def update(self, rule_id: str, **params: Any) -> Any:
        """Update a rule."""
        return self._http.put(f"/rules/{rule_id}", params)

    def delete(self, rule_id: str) -> Any:
        """Delete a rule."""
        return self._http.delete(f"/rules/{rule_id}")

    def test(self, rule_id: str, **sample_data: Any) -> Any:
        """Test a rule with sample data."""
        return self._http.post(f"/rules/{rule_id}/test", sample_data)


# ─── Resource: Audit & Compliance ──────────────────────────────

class AuditResource:
    """Audit trail and compliance management."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.compliance = ComplianceResource(http)

    def list(self, **params: Any) -> Any:
        """Query audit trail."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/audit/trail", params=clean or None)

    def get(self, entry_id: str) -> Any:
        """Get a single audit entry."""
        return self._http.get(f"/audit/trail/{entry_id}")

    def summary(self, **params: Any) -> Any:
        """Get audit summary."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/audit/summary", params=clean or None)

    def ingest(self, events: List[Dict[str, Any]]) -> Any:
        """Ingest audit events in bulk."""
        return self._http.post("/audit/ingest", {"events": events})

    # ── Print history (forensic record of every job) ──────────────────

    def print_history(
        self,
        *,
        start: Optional[str] = None,
        end: Optional[str] = None,
        printer_id: Optional[str] = None,
        design_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        page_token: Optional[str] = None,
    ) -> Any:
        """Query the print history (who printed what, where, when)."""
        return self._http.get("/audit/print-history", params={
            "start": start, "end": end, "printerId": printer_id,
            "designId": design_id, "status": status, "limit": limit,
            "page_token": page_token,
        })

    def print_history_entry(self, job_id: str) -> Any:
        """Full forensic record of one print job."""
        return self._http.get(f"/audit/print-history/{job_id}")

    def print_artifacts(self, job_id: str) -> Any:
        """List the byte-level artefacts captured for a print job."""
        return self._http.get(f"/audit/print-history/{job_id}/artifacts")

    def print_artifact(self, job_id: str, kind: str, *, as_: Optional[str] = None) -> Any:
        """Get a signed download URL for one captured artefact."""
        return self._http.get(f"/audit/print-history/{job_id}/artifacts/{kind}", params={"as": as_})

    def verify_print(
        self,
        job_id: str,
        *,
        expect_status: Optional[str] = None,
        expect_design_id: Optional[str] = None,
        expect_printer_id: Optional[str] = None,
        expect_copies: Optional[int] = None,
    ) -> Any:
        """Verify a print job against the compliance trail."""
        return self._http.get(f"/audit/print-history/{job_id}/verify", params={
            "expect_status": expect_status, "expect_design_id": expect_design_id,
            "expect_printer_id": expect_printer_id, "expect_copies": expect_copies,
        })

    def verify_chain(
        self, *, start_seq: Optional[int] = None, end_seq: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> Any:
        """Verify the integrity of the hash-chained audit log over a seq range."""
        return self._http.get("/audit/verify-chain", params={
            "start_seq": start_seq, "end_seq": end_seq, "limit": limit,
        })


class WorkflowsResource:
    """Visual label workflows: build, test and trigger them from code."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def capabilities(self) -> Any:
        """The workflow building contract: node types, ports and config."""
        return self._http.get("/workflows/capabilities")

    def list(self, *, limit: Optional[int] = None, page_token: Optional[str] = None) -> Any:
        """List workflows."""
        return self._http.get("/workflows", params={"limit": limit, "page_token": page_token})

    def get(self, workflow_id: str) -> Any:
        """Get one workflow (nodes, edges, version)."""
        return self._http.get(f"/workflows/{workflow_id}")

    def create(
        self,
        *,
        name: str,
        nodes: Optional[List[Dict[str, Any]]] = None,
        edges: Optional[List[Dict[str, Any]]] = None,
        enabled: bool = True,
        description: Optional[str] = None,
    ) -> Any:
        """Create a workflow."""
        body: Dict[str, Any] = {
            "name": name, "nodes": nodes or [], "edges": edges or [], "enabled": enabled,
        }
        if description is not None:
            body["description"] = description
        return self._http.post("/workflows", body)

    def replace(self, workflow_id: str, workflow: Dict[str, Any]) -> Any:
        """Replace a workflow's whole graph (bumps its version)."""
        return self._http.put(f"/workflows/{workflow_id}", workflow)

    def update(self, workflow_id: str, **fields: Any) -> Any:
        """Patch name, description, canvas, nodes, edges or enabled."""
        return self._http.patch(f"/workflows/{workflow_id}", fields)

    def delete(self, workflow_id: str) -> Any:
        """Delete a workflow."""
        return self._http.delete(f"/workflows/{workflow_id}")

    def test(self, workflow_id: str, row: Optional[Dict[str, Any]] = None) -> Any:
        """Dry-run a workflow with a sample record. Nothing prints."""
        return self._http.post(f"/workflows/{workflow_id}/test", {"row": row or {}})

    def list_triggers(self, workflow_id: str) -> Any:
        """List the inbound trigger tokens of a workflow."""
        return self._http.get(f"/workflows/{workflow_id}/triggers")

    def create_trigger(
        self, workflow_id: str, *, node_id: Optional[str] = None, signed: bool = False,
    ) -> Any:
        """Mint an inbound trigger URL. With ``signed=True`` the response carries
        a ``secret`` (shown once) that :meth:`fire` uses to sign each call."""
        body: Dict[str, Any] = {"signed": signed}
        if node_id is not None:
            body["node_id"] = node_id
        return self._http.post(f"/workflows/{workflow_id}/triggers", body)

    def delete_trigger(self, workflow_id: str, token: str) -> Any:
        """Revoke an inbound trigger token."""
        return self._http.delete(f"/workflows/{workflow_id}/triggers/{token}")

    def fire(
        self,
        workflow_id: str,
        token: str,
        row: Dict[str, Any],
        *,
        secret: Optional[str] = None,
    ) -> Any:
        """Run a workflow with ``row`` through its inbound trigger.

        Pass ``secret`` for a signed trigger: the exact request bytes are signed
        with HMAC-SHA256 and sent as ``X-LabelInn-Signature: sha256=<hex>``.
        """
        raw = json.dumps(row, separators=(",", ":")).encode("utf-8")
        headers: Dict[str, str] = {}
        if secret:
            digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
            headers["X-LabelInn-Signature"] = f"sha256={digest}"
        return self._http.request(
            "POST", f"/workflows/{workflow_id}/trigger/{token}",
            raw_body=raw, extra_headers=headers,
        )


class ComplianceResource:
    """Serialization pool management for regulatory compliance."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create_pool(self, **params: Any) -> Any:
        """Create a serialization pool."""
        return self._http.post("/audit/compliance/pools", params)

    def list_pools(self, **params: Any) -> Any:
        """List serialization pools."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/audit/compliance/pools", params=clean or None)

    def get_pool(self, pool_id: str) -> Any:
        """Get pool details."""
        return self._http.get(f"/audit/compliance/pools/{pool_id}")

    def allocate(self, pool_id: str, **params: Any) -> Any:
        """Allocate serial numbers from a pool."""
        return self._http.post(f"/audit/compliance/pools/{pool_id}/allocate", params)

    def void(self, pool_id: str, **params: Any) -> Any:
        """Void serial numbers."""
        return self._http.post(f"/audit/compliance/pools/{pool_id}/void", params)

    def report(self, pool_id: str) -> Any:
        """Get compliance report for a pool."""
        return self._http.get(f"/audit/compliance/pools/{pool_id}/report")

    def sign(self, **params: Any) -> Any:
        """Sign a design compliance review (opt-in ``compliance_review`` scope).

        ``companyId``, ``designId``, ``decision`` (approved/rejected), ``notes``
        (required when rejecting), ``scope``, ``reviewerRole``.
        """
        return self._http.post("/compliance/sign", params)


# ─── Resource: Sites & Geo-Routing ─────────────────────────────

class SitesResource:
    """Multi-site management and geo-routing."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, **params: Any) -> Any:
        """Create a site."""
        return self._http.post("/sites", params)

    def list(self, **params: Any) -> Any:
        """List all sites."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/sites", params=clean or None)

    def get(self, site_id: str) -> Any:
        """Get site details."""
        return self._http.get(f"/sites/{site_id}")

    def update(self, site_id: str, **params: Any) -> Any:
        """Update a site."""
        return self._http.put(f"/sites/{site_id}", params)

    def delete(self, site_id: str) -> Any:
        """Delete a site."""
        return self._http.delete(f"/sites/{site_id}")

    def nearest(self, *, lat: float, lng: float) -> Any:
        """Find the nearest site to coordinates."""
        return self._http.get("/sites/nearest", params={"lat": lat, "lon": lng})

    def assign_printers(self, site_id: str, **params: Any) -> Any:
        """Assign printers to a site."""
        return self._http.post(f"/sites/{site_id}/printers", params)

    def remove_printer(self, site_id: str, printer_id: str) -> Any:
        """Remove a printer from a site."""
        return self._http.delete(f"/sites/{site_id}/printers/{printer_id}")

    def analytics(self, site_id: str, **params: Any) -> Any:
        """Get analytics for a site."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get(f"/sites/{site_id}/analytics", params=clean or None)


# ─── Resource: Analytics ────────────────────────────────────────

class AnalyticsResource:
    """Predictive analytics and digital twin."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def predictions(self, printer_id: str) -> Any:
        """Get supply predictions for a printer."""
        return self._http.get(f"/analytics/predictions/{printer_id}")

    def fleet_trends(self, **params: Any) -> Any:
        """Get fleet-wide trend data."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/analytics/fleet/trends", params=clean or None)

    def quality_score(self, printer_id: str) -> Any:
        """Get print quality score for a printer."""
        return self._http.get(f"/analytics/quality/{printer_id}")

    def simulate(self, **params: Any) -> Any:
        """Run a digital twin simulation."""
        return self._http.post("/analytics/digital-twin/simulate", params)

    def compare(self, **params: Any) -> Any:
        """Compare digital twin scenarios."""
        return self._http.post("/analytics/digital-twin/compare", params)


# ─── Resource: Usage ────────────────────────────────────────────

class UsageResource:
    """Quota and usage tracking."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def summary(self) -> Any:
        """Get current usage summary and limits."""
        return self._http.get("/usage")

    def daily(self, **params: Any) -> Any:
        """Get daily usage breakdown."""
        clean = {k: v for k, v in params.items() if v is not None}
        return self._http.get("/usage/daily", params=clean or None)
