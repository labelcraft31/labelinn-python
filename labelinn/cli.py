"""LabelInn CLI — command-line tool for the LabelInn Cloud Print API."""

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

from labelinn.client import LabelInn
from labelinn.errors import LabelInnError
from labelinn.version import __version__


def _get_client(args: argparse.Namespace) -> LabelInn:
    import pathlib

    api_key = getattr(args, "key", None) or os.environ.get("LABELINN_API_KEY", "")
    if not api_key:
        creds = pathlib.Path.home() / ".labelinn" / "credentials.json"
        if creds.exists():
            try:
                config = json.loads(creds.read_text())
                api_key = config.get("api_key", "")
            except (json.JSONDecodeError, OSError):
                pass
    if not api_key:
        print("Error: No API key. Run 'labelinn login', set LABELINN_API_KEY, or use --key <key>", file=sys.stderr)
        sys.exit(1)
    kwargs: Dict[str, Any] = {}
    if getattr(args, "base_url", None):
        kwargs["base_url"] = args.base_url
    return LabelInn(api_key, **kwargs)


def _output(data: Any, as_json: bool = False) -> None:
    clean = dict(data) if isinstance(data, dict) else data
    if isinstance(clean, dict):
        clean.pop("_rate_limit", None)
        clean.pop("_idempotent", None)
    print(json.dumps(clean, indent=2, default=str))


def _table(rows: List[Dict[str, Any]], columns: List[str]) -> None:
    if not rows:
        print("(none)")
        return
    widths = {c: len(c) for c in columns}
    for row in rows:
        for c in columns:
            widths[c] = max(widths[c], len(str(row.get(c, ""))))
    header = "  ".join(c.upper().ljust(widths[c]) for c in columns)
    sep = "  ".join("-" * widths[c] for c in columns)
    print(header)
    print(sep)
    for row in rows:
        print("  ".join(str(row.get(c, "")).ljust(widths[c]) for c in columns))


def cmd_test(args: argparse.Namespace) -> None:
    client = _get_client(args)
    mode = "TEST (sandbox)" if client.is_test_mode else "LIVE"
    print(f"Mode: {mode}")
    print("Checking connectivity...")
    result = client.fleet.list()
    printers = result.get("printers", result) if isinstance(result, dict) else result
    count = len(printers) if isinstance(printers, list) else 0
    print(f"Connected! Found {count} printer(s).")
    rl = result.get("_rate_limit") if isinstance(result, dict) else None
    if rl:
        print(f"  Rate limit: {rl['remaining']}/{rl['limit']} remaining")


def cmd_printers(args: argparse.Namespace) -> None:
    client = _get_client(args)
    printer_id: Optional[str] = getattr(args, "printer_id", None)
    if printer_id:
        if getattr(args, "identify", False):
            client.fleet.identify(printer_id)
            print(f"Identify command sent to {printer_id}")
        elif getattr(args, "media", None):
            media = json.loads(args.media)
            client.fleet.set_media(printer_id, **media)
            print(f"Media definition set on {printer_id}")
        elif getattr(args, "update_data", None):
            updates = json.loads(args.update_data)
            client.fleet.update(printer_id, **updates)
            print(f"Printer {printer_id} updated")
        elif getattr(args, "status_only", False):
            _output(client.fleet.status(printer_id))
        else:
            _output(client.fleet.get(printer_id))
    else:
        result = client.fleet.list()
        printers = result.get("printers", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result, as_json=True)
        else:
            _table(
                printers if isinstance(printers, list) else [],
                ["id", "name", "status", "model", "connection"],
            )


def cmd_print(args: argparse.Namespace) -> None:
    client = _get_client(args)
    params: Dict[str, Any] = {"printer_id": args.printer_id}

    if args.zpl:
        params["payload_type"] = "zpl"
        params["payload_data"] = args.zpl
    elif args.image_url:
        params["payload_type"] = "image"
        params["image_url"] = args.image_url
    elif args.design:
        params["payload_type"] = "template"
        params["design_id"] = args.design
        if args.data:
            params["data"] = json.loads(args.data)
    else:
        print("Error: Specify --zpl, --image-url, or --design", file=sys.stderr)
        sys.exit(1)

    if args.copies:
        params["copies"] = args.copies
    if args.name:
        params["job_name"] = args.name
    if getattr(args, "priority", None):
        params["priority"] = args.priority
    if getattr(args, "print_at", None):
        params["print_at"] = args.print_at

    kwargs: Dict[str, Any] = {}
    if args.idempotency_key:
        kwargs["idempotency_key"] = args.idempotency_key

    job = client.print.create(**params, **kwargs)
    if getattr(args, "json_output", False):
        _output(job)
    else:
        print("Print job submitted")
        print(f"  Job ID:  {job.get('id', '?')}")
        print(f"  Status:  {job.get('status', '?')}")


def cmd_jobs(args: argparse.Namespace) -> None:
    client = _get_client(args)
    job_id: Optional[str] = getattr(args, "job_id", None)
    if job_id:
        if getattr(args, "cancel", False):
            client.print.cancel(job_id)
            print(f"Job {job_id} cancelled")
        elif getattr(args, "retry", False):
            result = client.print.retry(job_id)
            print(f"Retried job {job_id} → new job {result.get('id', '?')}")
        elif getattr(args, "reprint", False):
            overrides: Dict[str, Any] = {}
            if getattr(args, "printer_id_override", None):
                overrides["printer_id"] = args.printer_id_override
            if getattr(args, "copies_override", None):
                overrides["copies"] = args.copies_override
            result = client.print.reprint(job_id, **overrides)
            print(f"Reprinted job {job_id} → new job {result.get('id', '?')}")
        else:
            _output(client.print.get(job_id))
    else:
        kwargs: Dict[str, Any] = {}
        if getattr(args, "filter_status", None):
            kwargs["status"] = args.filter_status
        if getattr(args, "limit", None):
            kwargs["limit"] = args.limit
        result = client.print.list(**kwargs)
        jobs = result.get("jobs", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result)
        else:
            _table(
                jobs if isinstance(jobs, list) else [],
                ["id", "status", "printer_id", "payload_type", "created_at"],
            )


def cmd_groups(args: argparse.Namespace) -> None:
    client = _get_client(args)
    action: Optional[str] = getattr(args, "action", None)

    if action == "create":
        name = args.group_name
        printer_ids = args.printer_ids or []
        result = client.fleet.groups.create(name=name, printer_ids=printer_ids)
        print(f"Group created: {result.get('id', '?')}")
    elif action == "get":
        _output(client.fleet.groups.get(args.group_id))
    elif action == "update":
        updates = json.loads(args.update_data)
        client.fleet.groups.update(args.group_id, **updates)
        print(f"Group {args.group_id} updated")
    elif action == "delete":
        client.fleet.groups.delete(args.group_id)
        print(f"Group {args.group_id} deleted")
    else:
        result = client.fleet.groups.list()
        groups = result.get("groups", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result)
        else:
            _table(
                groups if isinstance(groups, list) else [],
                ["id", "name", "printer_ids"],
            )


def cmd_designs(args: argparse.Namespace) -> None:
    client = _get_client(args)
    design_id: Optional[str] = getattr(args, "design_id", None)
    if design_id:
        if getattr(args, "revisions", False):
            result = client.designs.revisions(design_id)
            revisions = result.get("revisions", result) if isinstance(result, dict) else result
            if getattr(args, "json_output", False):
                _output(result)
            else:
                _table(
                    revisions if isinstance(revisions, list) else [],
                    ["revision_id", "created_at", "author", "summary"],
                )
        else:
            _output(client.designs.get(design_id))
    else:
        result = client.designs.list()
        designs = result.get("designs", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result)
        else:
            _table(
                designs if isinstance(designs, list) else [],
                ["id", "name", "size", "page_count"],
            )


def cmd_batch(args: argparse.Namespace) -> None:
    client = _get_client(args)
    file_path = args.file
    try:
        with open(file_path, "r") as f:
            payload = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found: {file_path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {file_path}: {e}", file=sys.stderr)
        sys.exit(1)

    jobs = payload if isinstance(payload, list) else payload.get("jobs", [])
    if not jobs:
        print("Error: No jobs found in file. Expected a JSON array or {\"jobs\": [...]}", file=sys.stderr)
        sys.exit(1)

    result = client.print.batch(jobs)
    if getattr(args, "json_output", False):
        _output(result)
    else:
        total = result.get("total_jobs", len(jobs))
        ok = result.get("successful", 0)
        fail = result.get("failed", 0)
        print(f"Batch submitted: {total} jobs ({ok} succeeded, {fail} failed)")
        bid = result.get("batch_id")
        if bid:
            print(f"  Batch ID: {bid}")


def cmd_login(args: argparse.Namespace) -> None:
    import pathlib

    config_dir = pathlib.Path.home() / ".labelinn"
    config_file = config_dir / "credentials.json"

    if getattr(args, "action", None) == "status":
        if config_file.exists():
            config = json.loads(config_file.read_text())
            key = config.get("api_key", "")
            prefix = key[:15] + "..." if len(key) > 15 else key
            print(f"Logged in: {prefix}")
            print(f"  Mode: {'TEST' if key.startswith('sk_test_') else 'LIVE'}")
            print(f"  Config: {config_file}")
        else:
            print("Not logged in. Run: labelinn login")
        return

    if getattr(args, "action", None) == "logout":
        if config_file.exists():
            config_file.unlink()
            print("Logged out. Credentials removed.")
        else:
            print("Not logged in.")
        return

    # Login flow
    api_key = getattr(args, "api_key", None)
    if not api_key:
        print("Enter your LabelInn API key.")
        print("  Get one at: https://labelinn.com → Settings → API Keys")
        print()
        try:
            api_key = input("API Key: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(130)

    if not api_key:
        print("Error: No API key provided.", file=sys.stderr)
        sys.exit(1)
    if not api_key.startswith(("sk_live_", "sk_test_")):
        print("Error: API key must start with sk_live_ or sk_test_", file=sys.stderr)
        sys.exit(1)

    # Test the key
    print("Verifying key...")
    try:
        test_client = LabelInn(api_key)
        result = test_client.fleet.list()
        printers = result.get("printers", result) if isinstance(result, dict) else result
        count = len(printers) if isinstance(printers, list) else 0
    except LabelInnError as e:
        print(f"Error: Key verification failed — {e.message}", file=sys.stderr)
        sys.exit(1)

    # Save credentials
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file.write_text(json.dumps({"api_key": api_key}, indent=2))
    # Restrict permissions on Unix
    try:
        config_file.chmod(0o600)
    except OSError:
        pass

    mode = "TEST (sandbox)" if api_key.startswith("sk_test_") else "LIVE"
    print(f"Logged in! Mode: {mode}, {count} printer(s) found.")
    print(f"  Credentials saved to {config_file}")
    print("  You can now run commands without --key flag.")


def cmd_discover(args: argparse.Namespace) -> None:
    client = _get_client(args)
    action: Optional[str] = getattr(args, "action", None)
    json_out = getattr(args, "json_output", False)

    if action == "status":
        session_id = args.session_id
        result = client.fleet.get_discovery_status(session_id)
        if json_out:
            _output(result)
        else:
            data = result if isinstance(result, dict) else {}
            print(f"Session: {data.get('session_id', session_id)}")
            print(f"Status:  {data.get('status', '?')}")
            printers = data.get("printers", [])
            if printers:
                print(f"Found {len(printers)} printer(s):")
                _table(printers, ["name", "address", "brand", "connection_type", "is_thermal"])
            else:
                print("No printers found yet.")
    elif action == "add":
        session_id = args.session_id
        address = args.address
        name = getattr(args, "printer_name", None)
        result = client.fleet.add_discovered_printer(session_id, address, name=name)
        if json_out:
            _output(result)
        else:
            data = result if isinstance(result, dict) else {}
            print("Printer added to fleet")
            print(f"  ID:     {data.get('id', '?')}")
            print(f"  Name:   {data.get('name', '?')}")
            print(f"  Status: {data.get('status', '?')}")
    else:
        # Start discovery
        device_id = getattr(args, "device_id", None)
        result = client.fleet.start_discovery(device_id=device_id)
        if json_out:
            _output(result)
        else:
            data = result if isinstance(result, dict) else {}
            print("Discovery session started")
            print(f"  Session ID: {data.get('session_id', '?')}")
            print(f"  Status:     {data.get('status', '?')}")
            sid = data.get("session_id", "<session_id>")
            print(f"\nPoll results with: labelinn discover status {sid}")


def cmd_webhooks(args: argparse.Namespace) -> None:
    client = _get_client(args)
    action: Optional[str] = getattr(args, "action", None)

    if action == "add":
        url = args.webhook_url
        events = args.events or ["print.job.completed", "print.job.failed"]
        result = client.webhooks.create(url=url, events=events)
        print("Webhook created")
        print(f"  ID:     {result.get('id', '?')}")
        print(f"  URL:    {result.get('url', url)}")
        signing_secret = result.get("signing_secret")
        if signing_secret:
            print(f"  Secret: {signing_secret}")
            print("  (Save this — it won't be shown again)")
    elif action == "rm":
        client.webhooks.delete(args.webhook_id)
        print(f"Webhook {args.webhook_id} deleted")
    elif action == "test":
        client.webhooks.test(args.webhook_id)
        print(f"Test ping sent to webhook {args.webhook_id}")
    elif action == "update":
        updates = json.loads(args.update_data)
        client.webhooks.update(args.webhook_id, **updates)
        print(f"Webhook {args.webhook_id} updated")
    elif action == "deliveries":
        result = client.webhooks.deliveries(args.webhook_id)
        deliveries = result.get("deliveries", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result)
        else:
            _table(
                deliveries if isinstance(deliveries, list) else [],
                ["id", "event", "status_code", "success", "attempted_at"],
            )
    else:
        result = client.webhooks.list()
        webhooks = result.get("webhooks", result) if isinstance(result, dict) else result
        if getattr(args, "json_output", False):
            _output(result)
        else:
            _table(
                webhooks if isinstance(webhooks, list) else [],
                ["id", "url", "events"],
            )


def cmd_connect(args: argparse.Namespace) -> None:
    client = _get_client(args)
    action: Optional[str] = getattr(args, "action", None)
    json_out = getattr(args, "json_output", False)

    if action == "sources":
        sub_action: Optional[str] = getattr(args, "sub_action", None)
        if sub_action == "create":
            params: dict = {"name": args.source_name}
            if getattr(args, "format", None):
                params["format"] = args.format
            if getattr(args, "description", None):
                params["description"] = args.description
            result = client.connect.create_source(**params)
            if json_out:
                _output(result)
            else:
                print("Source created")
                print(f"  ID:     {result.get('id', '?')}")
                print(f"  Name:   {result.get('name', '?')}")
                print(f"  Format: {result.get('format', 'auto')}")
        elif sub_action == "get":
            result = client.connect.get_source(args.source_id)
            if json_out:
                _output(result)
            else:
                print(f"Source: {result.get('name', result.get('id', '?'))}")
                print(f"  ID:      {result.get('id', '?')}")
                print(f"  Format:  {result.get('format', '?')}")
                print(f"  Records: {result.get('record_count', '?')}")
                print(f"  Active:  {result.get('is_active', '?')}")
        elif sub_action == "delete":
            client.connect.delete_source(args.source_id)
            print(f"Source {args.source_id} deleted")
        else:
            result = client.connect.list_sources()
            sources = result if isinstance(result, list) else result.get("sources", [])
            if json_out:
                _output(result)
            else:
                _table(sources, ["id", "name", "format", "record_count", "is_active"])

    elif action == "ingest":
        payload = None
        if getattr(args, "file", None):
            import pathlib
            payload = pathlib.Path(args.file).read_text(encoding="utf-8")
        elif getattr(args, "data", None):
            payload = args.data
        else:
            print("Provide --file <path> or --data <json>", file=sys.stderr)
            sys.exit(1)
        params = {"source_id": args.source_id, "payload": payload}
        if getattr(args, "format", None):
            params["format"] = args.format
        result = client.connect.ingest(**params)
        if json_out:
            _output(result)
        else:
            print(f"Ingested {result.get('records_count', '?')} records into {result.get('source_id', '?')}")
            print(f"  Format: {result.get('format', '?')}")

    elif action == "test-parse":
        payload = None
        if getattr(args, "file", None):
            import pathlib
            payload = pathlib.Path(args.file).read_text(encoding="utf-8")
        elif getattr(args, "data", None):
            payload = args.data
        else:
            print("Provide --file <path> or --data <json>", file=sys.stderr)
            sys.exit(1)
        params: dict = {"payload": payload}
        if getattr(args, "format", None):
            params["format"] = args.format
        result = client.connect.test_parse(**params)
        if json_out:
            _output(result)
        else:
            print(f"Format:  {result.get('format', '?')}")
            records = result.get("records", [])
            print(f"Records: {len(records)}")
            schema = result.get("schema", [])
            if schema:
                print("Schema:")
                _table(schema, ["path", "type", "sample"])

    elif action == "schema":
        result = client.connect.get_schema(args.source_id)
        if json_out:
            _output(result)
        else:
            fields = result.get("fields", result.get("schema", []))
            _table(fields if isinstance(fields, list) else [], ["path", "type", "sample"])

    elif action == "records":
        limit = getattr(args, "limit", None)
        result = client.connect.list_records(args.source_id, limit=limit)
        _output(result)

    elif action == "mappings":
        result = client.connect.get_mappings(args.source_id)
        _output(result)

    elif action == "print":
        params = {
            "source_id": args.source_id,
            "design_id": args.design_id,
            "printer_id": args.printer_id,
        }
        copies = getattr(args, "copies", None)
        if copies:
            params["copies"] = copies
        result = client.connect.print(**params)
        if json_out:
            _output(result)
        else:
            job_ids = result.get("job_ids", [])
            print(f"Print jobs created: {result.get('count', len(job_ids))}")
            if job_ids:
                print(f"  Job IDs: {', '.join(job_ids)}")
    else:
        print("Data Connect commands:")
        print("  connect sources              List connector sources")
        print("  connect sources get <id>     Get source details")
        print("  connect sources create <n>   Create a source")
        print("  connect sources delete <id>  Delete a source")
        print("  connect ingest <id>          Ingest data")
        print("  connect test-parse           Parse without storing")
        print("  connect schema <id>          Get detected schema")
        print("  connect records <id>         List records")
        print("  connect mappings <id>        Get mappings")
        print("  connect print <id>           Print from connector")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="labelinn",
        description="LabelInn CLI — developer tool for the LabelInn Cloud Print API",
    )
    parser.add_argument("--version", action="version", version=f"labelinn {__version__}")
    parser.add_argument("--key", help="API key (overrides LABELINN_API_KEY)")
    parser.add_argument("--base-url", dest="base_url", help="Override base URL")
    parser.add_argument("--json", dest="json_output", action="store_true", help="Raw JSON output")

    sub = parser.add_subparsers(dest="command")

    # test
    sub.add_parser("test", help="Verify API key and connectivity")

    # printers
    p_printers = sub.add_parser("printers", help="List or inspect printers")
    p_printers.add_argument("printer_id", nargs="?", help="Printer ID for details")
    p_printers.add_argument("--status", dest="status_only", action="store_true", help="Status only")
    p_printers.add_argument("--identify", action="store_true", help="Flash/beep printer to identify it")
    p_printers.add_argument("--media", help="Set media definition (JSON string)")
    p_printers.add_argument("--update", dest="update_data", help="Update printer metadata (JSON string)")

    # print
    p_print = sub.add_parser("print", help="Submit a print job")
    p_print.add_argument("printer_id", help="Target printer ID")
    p_print.add_argument("--zpl", help="Raw ZPL payload")
    p_print.add_argument("--image-url", dest="image_url", help="HTTPS image URL")
    p_print.add_argument("--design", help="Template design ID")
    p_print.add_argument("--data", help="Template variables (JSON string)")
    p_print.add_argument("--copies", type=int, help="Number of copies")
    p_print.add_argument("--name", help="Job name")
    p_print.add_argument("--idempotency-key", dest="idempotency_key", help="Idempotency key")
    p_print.add_argument("--priority", choices=["low", "normal", "high", "urgent"], help="Job priority")
    p_print.add_argument("--schedule", dest="print_at", help="Schedule print (ISO datetime)")

    # jobs
    p_jobs = sub.add_parser("jobs", help="List or inspect print jobs")
    p_jobs.add_argument("job_id", nargs="?", help="Job ID for details")
    p_jobs.add_argument("--cancel", action="store_true", help="Cancel the job")
    p_jobs.add_argument("--retry", action="store_true", help="Retry a failed job")
    p_jobs.add_argument("--reprint", action="store_true", help="Reprint a previous job")
    p_jobs.add_argument("--printer", dest="printer_id_override", help="Override printer (for retry/reprint)")
    p_jobs.add_argument("--copies", dest="copies_override", type=int, help="Override copies (for reprint)")
    p_jobs.add_argument("--status", dest="filter_status", help="Filter by status")
    p_jobs.add_argument("--limit", type=int, help="Max results")

    # groups
    p_groups = sub.add_parser("groups", help="Manage printer groups")
    grp_sub = p_groups.add_subparsers(dest="action")
    grp_create = grp_sub.add_parser("create", help="Create a printer group")
    grp_create.add_argument("group_name", help="Group name")
    grp_create.add_argument("printer_ids", nargs="*", help="Printer IDs to include")
    grp_get = grp_sub.add_parser("get", help="Get group details")
    grp_get.add_argument("group_id", help="Group ID")
    grp_update = grp_sub.add_parser("update", help="Update a group")
    grp_update.add_argument("group_id", help="Group ID")
    grp_update.add_argument("update_data", help="Update data (JSON string)")
    grp_delete = grp_sub.add_parser("delete", help="Delete a group")
    grp_delete.add_argument("group_id", help="Group ID")

    # discover
    p_discover = sub.add_parser("discover", help="Auto-discover printers on the network")
    disc_sub = p_discover.add_subparsers(dest="action")
    disc_start = disc_sub.add_parser("start", help="Start a discovery session")
    disc_start.add_argument("--device", dest="device_id", help="Edge Server device ID")
    disc_status = disc_sub.add_parser("status", help="Check discovery session status")
    disc_status.add_argument("session_id", help="Discovery session ID")
    disc_add = disc_sub.add_parser("add", help="Add a discovered printer to fleet")
    disc_add.add_argument("session_id", help="Discovery session ID")
    disc_add.add_argument("--address", required=True, help="Printer address")
    disc_add.add_argument("--name", dest="printer_name", help="Printer name")

    # designs
    p_designs = sub.add_parser("designs", help="List or inspect designs")
    p_designs.add_argument("design_id", nargs="?", help="Design ID for details")
    p_designs.add_argument("--revisions", action="store_true", help="Show revision history")

    # batch
    p_batch = sub.add_parser("batch", help="Batch print from JSON file")
    p_batch.add_argument("file", help="Path to JSON file with jobs array")

    # login
    p_login = sub.add_parser("login", help="Save API key for future commands")
    p_login.add_argument("action", nargs="?", choices=["status", "logout"], help="Check status or logout")
    p_login.add_argument("--key", dest="api_key", help="API key (skip interactive prompt)")

    # webhooks
    p_webhooks = sub.add_parser("webhooks", help="Manage webhook subscriptions")
    wh_sub = p_webhooks.add_subparsers(dest="action")
    wh_add = wh_sub.add_parser("add", help="Subscribe to events")
    wh_add.add_argument("webhook_url", help="Webhook endpoint URL")
    wh_add.add_argument("events", nargs="*", help="Event types (default: job completed/failed)")
    wh_rm = wh_sub.add_parser("rm", help="Delete a webhook")
    wh_rm.add_argument("webhook_id", help="Webhook ID")
    wh_test = wh_sub.add_parser("test", help="Send a test ping")
    wh_test.add_argument("webhook_id", help="Webhook ID")
    wh_update = wh_sub.add_parser("update", help="Update a webhook")
    wh_update.add_argument("webhook_id", help="Webhook ID")
    wh_update.add_argument("update_data", help="Update data (JSON string)")
    wh_deliveries = wh_sub.add_parser("deliveries", help="List delivery attempts")
    wh_deliveries.add_argument("webhook_id", help="Webhook ID")

    # connect
    p_connect = sub.add_parser("connect", help="Data Connect — enterprise integrations")
    conn_sub = p_connect.add_subparsers(dest="action")

    conn_sources = conn_sub.add_parser("sources", help="Manage connector sources")
    src_sub = conn_sources.add_subparsers(dest="sub_action")
    src_create = src_sub.add_parser("create", help="Create a source")
    src_create.add_argument("source_name", help="Source name")
    src_create.add_argument("--format", help="Data format (csv, json, xml)")
    src_create.add_argument("--description", help="Source description")
    src_get = src_sub.add_parser("get", help="Get source details")
    src_get.add_argument("source_id", help="Source ID")
    src_delete = src_sub.add_parser("delete", help="Delete a source")
    src_delete.add_argument("source_id", help="Source ID")

    conn_ingest = conn_sub.add_parser("ingest", help="Ingest data into a source")
    conn_ingest.add_argument("source_id", help="Source ID")
    conn_ingest.add_argument("--file", help="Path to data file")
    conn_ingest.add_argument("--data", help="Inline data (JSON string)")
    conn_ingest.add_argument("--format", help="Data format (csv, json, xml)")

    conn_test = conn_sub.add_parser("test-parse", help="Parse data without storing")
    conn_test.add_argument("--file", help="Path to data file")
    conn_test.add_argument("--data", help="Inline data (JSON string)")
    conn_test.add_argument("--format", help="Data format (csv, json, xml)")

    conn_schema = conn_sub.add_parser("schema", help="Get detected schema")
    conn_schema.add_argument("source_id", help="Source ID")

    conn_records = conn_sub.add_parser("records", help="List ingested records")
    conn_records.add_argument("source_id", help="Source ID")
    conn_records.add_argument("--limit", type=int, help="Max records to return")

    conn_mappings = conn_sub.add_parser("mappings", help="Get field mappings")
    conn_mappings.add_argument("source_id", help="Source ID")

    conn_print = conn_sub.add_parser("print", help="Print from connector data")
    conn_print.add_argument("source_id", help="Source ID")
    conn_print.add_argument("--design", dest="design_id", required=True, help="Design ID")
    conn_print.add_argument("--printer", dest="printer_id", required=True, help="Printer ID")
    conn_print.add_argument("--copies", type=int, help="Number of copies")

    # Inject --key, --base-url, --json into argv before subcommand
    # so they can be used in any position (e.g. "labelinn test --key xxx")
    import sys as _sys
    raw = _sys.argv[1:]
    global_flags = {"--key": 1, "--base-url": 1, "--json": 0}
    extracted = []
    rest = []
    i = 0
    while i < len(raw):
        if raw[i] in global_flags:
            nargs = global_flags[raw[i]]
            extracted.append(raw[i])
            if nargs and i + 1 < len(raw):
                extracted.append(raw[i + 1])
                i += 1
        else:
            rest.append(raw[i])
        i += 1
    args = parser.parse_args(extracted + rest)

    if not args.command:
        parser.print_help()
        sys.exit(0)

    try:
        commands = {
            "test": cmd_test,
            "printers": cmd_printers,
            "print": cmd_print,
            "jobs": cmd_jobs,
            "batch": cmd_batch,
            "groups": cmd_groups,
            "designs": cmd_designs,
            "discover": cmd_discover,
            "webhooks": cmd_webhooks,
            "connect": cmd_connect,
            "login": cmd_login,
        }
        handler = commands.get(args.command)
        if handler:
            handler(args)
        else:
            parser.print_help()
            sys.exit(1)
    except LabelInnError as e:
        print(f"API Error [{e.status}] {e.code}: {e.message}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
