"""
Example: Print a shipping label from a template.

Usage:
    LABELINN_API_KEY=sk_test_xxx python examples/print_shipping_label.py
"""

import os

from labelinn import LabelInn

def main():
    client = LabelInn(os.environ["LABELINN_API_KEY"])

    # 1. Find an online printer
    result = client.fleet.list(status="online")
    printers = result.get("printers", [])
    if not printers:
        print("No printers online. Connect a printer in the LabelInn app first.")
        return

    printer = printers[0]
    print(f"Using printer: {printer['name']} ({printer['id']})")

    # 2. List available designs
    result = client.designs.list()
    designs = result.get("designs", [])
    print(f"Found {len(designs)} design(s)")

    if not designs:
        # 3a. No designs — print raw ZPL
        print("No designs found. Printing a test ZPL label...")
        job = client.print.create(
            printer_id=printer["id"],
            payload_type="zpl",
            payload_data="^XA^FO50,50^ADN,36,20^FDHello from LabelInn API!^FS^XZ",
            job_name="API Test Label",
        )
        print(f"Job {job['id']} → {job['status']}")
        return

    # 3b. Use the first design as a template
    design = designs[0]
    vars_result = client.designs.list_variables(design["id"])
    variables = vars_result.get("variables", [])
    print(f'Design "{design["name"]}" has {len(variables)} variable(s)')

    # 4. Print the template with sample data
    sample_data = {}
    for v in variables:
        key = v.get("key") or v.get("name", "unknown")
        sample_data[key] = f"Sample {key}"

    job = client.print.create(
        printer_id=printer["id"],
        payload_type="template",
        design_id=design["id"],
        data=sample_data,
        job_name="Shipping Label Example",
    )

    print("Print job submitted!")
    print(f"  Job ID: {job['id']}")
    print(f"  Status: {job['status']}")


if __name__ == "__main__":
    main()
