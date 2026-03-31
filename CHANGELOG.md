# Changelog

All notable changes to the LabelInn Python SDK will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/).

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
