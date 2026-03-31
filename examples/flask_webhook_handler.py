"""
Example: Verify LabelInn webhook signatures in Flask.

Usage:
    pip install flask labelinn
    WEBHOOK_SECRET=whsec_xxx python examples/flask_webhook_handler.py
"""

import os
from flask import Flask, request, jsonify
from labelinn.webhooks import verify_signature

app = Flask(__name__)
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")


@app.route("/webhooks/labelinn", methods=["POST"])
def handle_webhook():
    # 1. Verify the signature
    signature = request.headers.get("X-LabelInn-Signature", "")
    if not verify_signature(request.data.decode(), signature, WEBHOOK_SECRET):
        return jsonify({"error": "Invalid signature"}), 401

    # 2. Process the event
    event = request.json
    event_type = event.get("event", "unknown")
    data = event.get("data", {})

    if event_type == "print.job.completed":
        print(f"Job {data.get('job_id')} completed on {data.get('printer_name')}")

    elif event_type == "print.job.failed":
        print(f"Job {data.get('job_id')} FAILED: {data.get('error_message')}")

    elif event_type == "printer.status.changed":
        print(f"Printer {data.get('printer_name')} is now {data.get('status')}")

    elif event_type == "printer.supply.low":
        print(f"Printer {data.get('printer_name')}: {data.get('supply_type')} low ({data.get('remaining')}%)")

    elif event_type == "test.ping":
        print("Test ping received!")

    else:
        print(f"Unhandled event: {event_type}")

    return jsonify({"received": True}), 200


if __name__ == "__main__":
    print(f"Starting webhook server on port 5000...")
    app.run(port=5000, debug=True)
