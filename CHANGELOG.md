# Changelog

All notable changes to the LabelInn Python SDK will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/).

## [3.2.0] - 2026-11-16

### Added

- `office={"fill_order": ...}` on `print.create()` / `designs.print()`:
  `top_left_lr` (default), `top_right_rl`, `bottom_left_lr` or
  `bottom_right_rl`, the order labels are laid onto the sheet. The valid values
  are exported as `labelinn.OFFICE_FILL_ORDERS`.
- Docs: a bare `payload_type="image"` to an Epson colour printer is refused with
  `PRINTER_LANGUAGE_MISMATCH` (`accepted_payload_types: ["template"]`); `zpl` is
  also refused for receipt, Phomemo, DYMO and Brother QL printers. README
  sections for office, receipt and Epson colour printers.

- One printer list: `fleet.list()` takes optional `family` (`label` | `office`)
  and `kind` (`label` | `receipt` | `color` | `office`) filters. Printers now
  carry `kind`, `family` / `printer_family` and `office` (None for label
  printers) with `payload_types` (`["template"]` or `["template", "image"]`).
- `print.create(office=...)` and `designs.print(office=...)`: sheet options for
  office printers (`sheet`, `grid`, `paper`, `start_at`, `collate`, `color`).
- Docs: `payload_type="image"` on an office printer accepts a PDF and prints one
  full page per image / PDF page unless a label size is given. New error code
  `PRINTER_LANGUAGE_MISMATCH` (ZPL to an ESC/POS, Phomemo, DYMO or Brother QL
  printer).
- Large files (PDF / images up to 25 MB): `print.create_upload()`,
  `print.get_upload()`, `print.upload_file()` (content type sniffed from the
  bytes, SHA-256, signed PUT with the returned headers and no auth header; over
  25 MB refused locally) and `print.print_file(printer_id, file, ...)` (inline
  `payload_data` when the base64 is at most 500 KB, otherwise upload +
  `upload_id`). `print.create(upload_id=...)`. Job responses may carry
  `upload_id`, `file_size_bytes`, `file_kind`, `failure_code`,
  `requeue_count`, `receipt_fit`; receipt printers `receipt_roll_mm` /
  `receipt_printable_mm`. Docs: `image_url` accepts files up to 25 MB; new
  error codes `PRINTER_APP_TOO_OLD`, `UPLOAD_*`, `UNSUPPORTED_MEDIA_TYPE`.
  <!-- UNIFIED PRINTERS R3 -->

## [3.1.0] - 2026-10-13

### Added

- `LabelInnEdge` — client for the local Edge API (`/local/v1/*`, port 6631),
  standard library only. `LabelInnEdge.from_descriptor()` reads
  `~/.labelinn/edge.json`; with `tlsSha256` there it uses https and pins the
  PC's self-signed certificate (checked after the handshake, before the request
  is sent; a mismatch raises `LabelInnEdgePinError`). Without a fingerprint it
  keeps using plain http for older PCs.
- `fleet.command()` / `fleet.get_command()` — two-way printer commands;
  `fleet.update()` documents access, site and lock fields.
- `connect.print_design()` (`POST /connect/print`) and `connect.custom`
  (custom API connections: list, create, get, update, delete, test, execute).
- `client.passport` — register, update, update_batch, reserve_identifiers,
  link_succession, set_page, generate_page, resolve.
- `client.labels.preview()`, `client.ufi.generate()` / `decode()`,
  `audit.compliance.sign()`, `client.relay.status()`.

### Fixed

- `sites.nearest()` sent `lng`; the API reads `lat` and `lon`, so every call
  failed with 400 `VALIDATION_ERROR`.
- `pytest tests/` (the CI command) failed at collection: the live suite
  `tests/test_all.py` read pytest's own argument as an API key. It now skips
  itself under pytest and still runs as a script.

## [3.0.0] - 2026-10-01

### Added

- `client.workflows` — build, test and trigger visual label workflows from code:
  `capabilities()`, `list()`, `get()`, `create()`, `replace()`, `update()`,
  `delete()`, `test()`, `list_triggers()`, `create_trigger()`,
  `delete_trigger()`, `fire()` (signs the request with HMAC-SHA256 when the
  trigger was minted with `signed=True`).
- Print history: `audit.print_history()`, `audit.print_history_entry()`,
  `audit.print_artifacts()`, `audit.print_artifact()`, `audit.verify_print()`,
  `audit.verify_chain()`.
- `fleet.supply_alerts()` — labels or ribbon low/out across the fleet.
- `designs.render_status()` and `designs.replace_page_element()` (PUT).

### Changed

- Every Cloud API operation in the OpenAPI spec is now reachable from the SDK.
  No existing method changed its signature; 2.x code runs unchanged.

## [1.1.0] - 2026-03-18

### Added

- `ConnectResource` — universal data ingestion (XML, CSV, JSON, TSV, NDJSON)
  - `connect.ingest()` — push data in any format
  - `connect.test_parse()` — dry-run parse without storing
  - `connect.sources.create/list/get/update/delete()` — manage connector sources
  - `connect.sources.records()` — list ingested records
  - `connect.sources.schema()` — get auto-discovered schema
  - `connect.sources.get_mappings/update_mappings()` — field→label mappings
  - `connect.sources.print_labels()` — print from connector data
- CLI: `labelinn connect sources`, `connect ingest`, `connect parse`

## [1.0.0] - 2026-03-30

### Added

- Initial public release
- `PrintResource` — create, list, get, cancel, reprint print jobs
- `FleetResource` — list printers, get details, check status
- `DesignsResource` — full design CRUD, element management, variables, clone, render, print
- `WebhooksResource` — create, list, delete, test webhook subscriptions
- `LabelInnError` and `RateLimitError` exception classes
- Idempotency support via `idempotency_key` parameter
- Test mode detection (`sk_test_*` keys)
- Rate limit info on every response
- CLI tool: `labelinn test|printers|print|jobs|designs|webhooks`
- Full type annotations (`py.typed`)
- Single dependency: `requests`
