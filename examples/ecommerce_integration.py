"""
Example: E-commerce order fulfillment integration.

Demonstrates how to integrate LabelInn with an e-commerce platform
to automatically print shipping labels when orders come in.

Usage:
    LABELINN_API_KEY=sk_test_xxx python examples/ecommerce_integration.py
"""

import os

from labelinn import LabelInn

SAMPLE_ORDERS = [
    {
        "id": "ORD-001",
        "customer": "Ali Yılmaz",
        "address": "Alsancak Mah, İzmir 35220",
        "tracking": "TR100200300",
        "weight_kg": 2.5,
    },
    {
        "id": "ORD-002",
        "customer": "Ayşe Demir",
        "address": "Kadıköy, İstanbul 34710",
        "tracking": "TR100200301",
        "weight_kg": 1.2,
    },
]


def main():
    client = LabelInn(os.environ["LABELINN_API_KEY"])

    # Find the warehouse printer
    result = client.fleet.list(status="online")
    printers = result.get("printers", [])
    if not printers:
        print("No printers online.")
        return

    printer = printers[0]

    # Find a shipping label template
    result = client.designs.list()
    designs = result.get("designs", [])
    shipping_template = next(
        (d for d in designs if "shipping" in d.get("name", "").lower() or "kargo" in d.get("name", "").lower()),
        None,
    )

    if not shipping_template:
        print("No shipping template found. Create one in the LabelInn app first.")
        print("Available designs:", ", ".join(d.get("name", "?") for d in designs) or "(none)")
        return

    print(f"Using template: {shipping_template['name']}")
    print(f"Using printer:  {printer['name']}")
    print()

    # Print labels for each order
    for order in SAMPLE_ORDERS:
        job = client.print.create(
            printer_id=printer["id"],
            payload_type="template",
            design_id=shipping_template["id"],
            data={
                "order_id": order["id"],
                "customer_name": order["customer"],
                "address": order["address"],
                "barcode": order["tracking"],
                "weight": f"{order['weight_kg']} kg",
            },
            job_name=f"Shipping: {order['id']}",
            idempotency_key=f"ship-{order['id']}",
        )
        print(f"  {order['id']} → {order['customer']} → Job {job['id']} ({job['status']})")

    print()
    print(f"{len(SAMPLE_ORDERS)} shipping labels queued!")


if __name__ == "__main__":
    main()
