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
from labelinn.errors import LabelInnError, RateLimitError
from labelinn.version import __version__

__all__ = [
    "LabelInn",
    "LabelInnError",
    "RateLimitError",
    "__version__",
]
