"""Main LabelInn client."""

from typing import Optional

from labelinn.http_client import HttpClient
from labelinn.resources import (
    AnalyticsResource,
    AuditResource,
    ConnectResource,
    DesignsResource,
    FleetGroupsResource,
    FleetResource,
    LabelsResource,
    PassportResource,
    PrintResource,
    RelayResource,
    RenderResource,
    RulesResource,
    SitesResource,
    UfiResource,
    UsageResource,
    WebhooksResource,
    WorkflowsResource,
)


class LabelInn:
    """LabelInn API client.

    Args:
        api_key: Your API key (``sk_live_xxx`` or ``sk_test_xxx``).
            Get one at https://labelinn.com → Settings → API Keys.
        base_url: Override the API base URL (default: ``https://labelinn.com/v1``).
        timeout: Request timeout in seconds (default: 30).

    Example::

        from labelinn import LabelInn

        client = LabelInn("sk_test_xxxxx")
        printers = client.fleet.list()
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
    ) -> None:
        if not api_key or not isinstance(api_key, str):
            raise ValueError(
                "LabelInn: api_key is required. "
                "Get one at https://labelinn.com → Settings → API Keys"
            )
        if not api_key.startswith(("sk_live_", "sk_test_")):
            raise ValueError("LabelInn: api_key must start with sk_live_ or sk_test_")

        kwargs = {}
        if base_url is not None:
            kwargs["base_url"] = base_url
        if timeout is not None:
            kwargs["timeout"] = timeout

        self._http = HttpClient(api_key, **kwargs)

        self.print = PrintResource(self._http)
        """Print job operations."""

        self.fleet = FleetResource(self._http)
        """Printer fleet management."""

        self.designs = DesignsResource(self._http)
        """Design and template management."""

        self.webhooks = WebhooksResource(self._http)
        """Webhook subscriptions."""

        self.connect = ConnectResource(self._http)
        """Data Connect — enterprise data ingestion (SAP, Oracle, CSV, XML, JSON)."""

        self.passport = PassportResource(self._http)
        """EU Digital Product Passports."""

        self.labels = LabelsResource(self._http)
        """GHS chemical label preview (no print)."""

        self.ufi = UfiResource(self._http)
        """UFI generate / decode."""

        self.relay = RelayResource(self._http)
        """Edge-to-cloud relay status."""

        self.render = RenderResource(self._http)
        """Cloud label rendering."""

        self.rules = RulesResource(self._http)
        """No-code automation rules engine."""

        self.audit = AuditResource(self._http)
        """Audit trail, print history and compliance management."""

        self.workflows = WorkflowsResource(self._http)
        """Visual label workflows: build, test and trigger them from code."""

        self.sites = SitesResource(self._http)
        """Multi-site management and geo-routing."""

        self.analytics = AnalyticsResource(self._http)
        """Predictive analytics and digital twin."""

        self.usage = UsageResource(self._http)
        """Quota and usage tracking."""

    @property
    def is_test_mode(self) -> bool:
        """Returns ``True`` if using a test API key."""
        return self._http.api_key.startswith("sk_test_")
