"""
LabelInn Python SDK — Official client for the LabelInn Cloud Print API.

Usage:
    from labelinn import LabelInn

    client = LabelInn("sk_test_xxxxx")

    # Print a label from a template
    job = client.print.create(
        printer_id="prt_abc123",
        payload_type="template",
        design_id="dsg_shipping",
        data={"barcode": "TR123", "name": "Ali"},
    )
    print(f"Job {job['id']} → {job['status']}")
"""

from labelinn.client import LabelInn
from labelinn.edge import LabelInnEdge, LabelInnEdgeError, LabelInnEdgePinError
from labelinn.errors import LabelInnError, RateLimitError
from labelinn.resources import OFFICE_FILL_ORDERS
from labelinn.version import __version__

__all__ = [
    "LabelInn",
    "LabelInnEdge",
    "LabelInnEdgeError",
    "LabelInnEdgePinError",
    "LabelInnError",
    "OFFICE_FILL_ORDERS",
    "RateLimitError",
    "__version__",
]
