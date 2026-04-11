"""API resource classes for LabelInn."""

from typing import Any, Dict, List, Optional, Union

from labelinn.http_client import HttpClient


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
    ) -> Any:
        """Submit a print job.

        Args:
            printer_id: Target printer ID.
            payload_type: One of ``"zpl"``, ``"image"``, or ``"template"``.
            payload_data: Raw ZPL string or base64 image data.
            image_url: HTTPS URL to an image (for ``payload_type="image"``).
            design_id: Template design ID (for ``payload_type="template"``).
            data: Variable values to fill into the template.
            job_name: Human-readable job label.
            copies: Number of copies (1–1000).
            media_width_mm: Label width override in millimetres.
            media_height_mm: Label height override in millimetres.
            idempotency_key: Unique key to prevent duplicate prints.

        Returns:
            The created print job object.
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
        """Reprint a previous job, optionally overriding fields."""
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
    ) -> Any:
        """List all printers with optional filters."""
        params: Dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if type is not None:
            params["type"] = type
        if connection is not None:
            params["connection"] = connection
        if limit is not None:
            params["limit"] = limit
        if page_token is not None:
            params["page_token"] = page_token
        return self._http.get("/fleet/printers", params=params)

    def get(self, printer_id: str) -> Any:
        """Get printer details and telemetry."""
        return self._http.get(f"/fleet/printers/{printer_id}")

    def status(self, printer_id: str) -> Any:
        """Get lightweight printer status snapshot."""
        return self._http.get(f"/fleet/printers/{printer_id}/status")

    def update(self, printer_id: str, **params: Any) -> Any:
        """Update printer metadata.

        Args:
            printer_id: Printer ID.
            name: New display name.
            metadata: Key-value metadata dict.
        """
        return self._http.put(f"/fleet/printers/{printer_id}", params)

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
    ) -> Any:
        """Print a design directly with variable data.

        Args:
            design_id: The design/template to print.
            printer_id: Target printer ID.
            data: Variable values to fill.
            copies: Number of copies.
        """
        body: Dict[str, Any] = {"printer_id": printer_id}
        if data is not None:
            body["data"] = data
        if copies is not None:
            body["copies"] = copies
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
        """Print labels from connector data."""
        body: Dict[str, Any] = {"printer_id": printer_id, "design_id": design_id, **kwargs}
        return self._http.post(f"/connect/sources/{source_id}/print", body)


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
        return self._http.get("/sites/nearest", params={"lat": lat, "lng": lng})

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
