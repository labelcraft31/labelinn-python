"""3.1.0 surface: printer commands, custom connections, passports, GHS/UFI,
and the local Edge client with certificate pinning.

Cloud calls are recorded offline (no network). The Edge tests run against real
local servers: plain http, and https with a throwaway self-signed certificate
made with the openssl CLI (skipped when openssl is not installed).
"""

import hashlib
import http.server
import json
import os
import shutil
import ssl
import subprocess
import threading
from urllib.parse import parse_qs, urlparse

import pytest

from labelinn import LabelInn, LabelInnEdge, LabelInnEdgeError, LabelInnEdgePinError, __version__
from labelinn.edge import normalize_fingerprint


class _Resp:
    ok = True
    status_code = 200
    headers = {}

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture
def client_and_calls():
    client = LabelInn("sk_test_abc")
    calls = []

    def fake_request(method, url, json=None, data=None, headers=None, timeout=None):
        calls.append({"method": method, "url": url, "json": json})
        return _Resp({"data": {"ok": True}})

    client._http._session.request = fake_request
    return client, calls


def _route(call):
    u = urlparse(call["url"])
    return f"{call['method']} {u.path}"


def _query(call):
    return {k: v[0] for k, v in parse_qs(urlparse(call["url"]).query).items()}


def test_version():
    assert __version__ == "3.2.0"


def test_printer_commands(client_and_calls):
    client, calls = client_and_calls
    client.fleet.command("prt_1", "STATUS", wait=False)
    client.fleet.get_command("prt_1", "cmd_9")
    client.fleet.update("prt_1", is_locked=True, lock_reason="service")
    assert [_route(c) for c in calls] == [
        "POST /v1/fleet/printers/prt_1/command",
        "GET /v1/fleet/printers/prt_1/commands/cmd_9",
        "PUT /v1/fleet/printers/prt_1",
    ]
    assert calls[0]["json"] == {"command": "STATUS", "wait": False}


# UNIFIED PRINTERS: kind/family filters and office print options.
def test_fleet_kind_filter_and_office_options(client_and_calls):
    client, calls = client_and_calls
    client.fleet.list(kind="receipt")
    client.fleet.list(family="office", kind="office")
    office = {"sheet": "a4-21", "paper": "a4", "start_at": 3, "collate": True, "color": "grayscale"}
    client.print.create(printer_id="prt_hp", payload_type="image",
                        image_url="https://x/doc.pdf", office=office)
    client.designs.print("dsg_1", printer_id="prt_hp", office={"sheet": "a4-1"})
    client.print.create(printer_id="prt_1", payload_type="zpl", payload_data="^XA^XZ")
    assert [_route(c) for c in calls] == [
        "GET /v1/fleet/printers",
        "GET /v1/fleet/printers",
        "POST /v1/print/jobs",
        "POST /v1/designs/dsg_1/print",
        "POST /v1/print/jobs",
    ]
    assert _query(calls[0]) == {"kind": "receipt"}
    assert _query(calls[1]) == {"family": "office", "kind": "office"}
    assert calls[2]["json"]["office"] == office
    assert calls[3]["json"]["office"] == {"sheet": "a4-1"}
    assert "office" not in calls[4]["json"]


def test_office_fill_order_passes_through(client_and_calls):
    from labelinn import OFFICE_FILL_ORDERS
    client, calls = client_and_calls
    assert OFFICE_FILL_ORDERS == ("top_left_lr", "top_right_rl", "bottom_left_lr", "bottom_right_rl")
    office = {"sheet": "a4-21", "fill_order": "bottom_right_rl"}
    client.print.create(printer_id="prt_hp", payload_type="template", design_id="dsg_1", office=office)
    client.designs.print("dsg_1", printer_id="prt_hp", office={"fill_order": "top_right_rl"})
    assert calls[0]["json"]["office"] == office
    assert calls[1]["json"]["office"] == {"fill_order": "top_right_rl"}


def test_connect_print_design_and_custom(client_and_calls):
    client, calls = client_and_calls
    client.connect.print_design(printer_id="p", design_id="d", row_start=1, row_count=5)
    client.connect.custom.list()
    client.connect.custom.create(name="Cargo", kind="cargo")
    client.connect.custom.get("c 1")
    client.connect.custom.update("c1", name="X")
    client.connect.custom.delete("c1")
    client.connect.custom.test("c1", operationId="list")
    client.connect.custom.execute("c1", operation_id="createShipment", dryRun=True)
    assert [_route(c) for c in calls] == [
        "POST /v1/connect/print",
        "GET /v1/connect/custom",
        "POST /v1/connect/custom",
        "GET /v1/connect/custom/c%201",
        "PUT /v1/connect/custom/c1",
        "DELETE /v1/connect/custom/c1",
        "POST /v1/connect/custom/c1/test",
        "POST /v1/connect/custom/c1/execute",
    ]
    assert calls[0]["json"] == {"printer_id": "p", "design_id": "d", "row_start": 1, "row_count": 5}
    assert calls[-1]["json"] == {"operationId": "createShipment", "dryRun": True}


def test_passports(client_and_calls):
    client, calls = client_and_calls
    client.passport.register(gtin="09506000134352", serial="A")
    client.passport.update(gtin="09506000134352", serial="A",
                           fields=[{"key": "state_of_health", "value": 90}])
    client.passport.update_batch([{"gtin": "1"}])
    client.passport.reserve_identifiers(count=2)
    client.passport.link_succession(previous="a", successor="b")
    client.passport.set_page(gtin="09506000134352", brand={"name": "B"})
    client.passport.generate_page(category="battery")
    client.passport.resolve("/01/09506000134352/21/A B")
    assert [_route(c) for c in calls] == [
        "POST /v1/passport",
        "POST /v1/passport/update",
        "POST /v1/passport/update/batch",
        "POST /v1/passport/identifiers",
        "POST /v1/passport/succession",
        "POST /v1/passport/page",
        "POST /v1/passport/page/ai",
        "GET /v1/passport/resolve/01/09506000134352/21/A%20B",
    ]
    assert calls[2]["json"] == {"updates": [{"gtin": "1"}]}
    assert _query(calls[7]) == {"format": "json"}


def test_labels_ufi_sign_relay_reprint(client_and_calls):
    client, calls = client_and_calls
    client.labels.preview(data={"h_codes": ["H225"]}, strict_level="strict")
    client.ufi.generate(vat="DE123", formulation_number=1, country_code="DE")
    client.ufi.decode("ABCD")
    client.audit.compliance.sign(companyId="c", designId="d", decision="approved")
    client.relay.status()
    client.print.reprint("job_1", media_width_mm=50)
    assert [_route(c) for c in calls] == [
        "POST /v1/labels/preview",
        "POST /v1/ufi/generate",
        "POST /v1/ufi/decode",
        "POST /v1/compliance/sign",
        "GET /v1/relay/status",
        "POST /v1/print/jobs/job_1/reprint",
    ]
    assert calls[1]["json"] == {"vat": "DE123", "formulationNumber": 1, "countryCode": "DE"}
    assert calls[5]["json"] == {"media_width_mm": 50}


def test_sites_nearest_sends_lon(client_and_calls):
    client, calls = client_and_calls
    client.sites.nearest(lat=41.01, lng=28.97)
    assert _route(calls[0]) == "GET /v1/sites/nearest"
    assert _query(calls[0]) == {"lat": "41.01", "lon": "28.97"}


# ── Edge ────────────────────────────────────────────────────────────────────


def test_fingerprint_and_constructor_guards():
    hx = "ab" * 32
    assert normalize_fingerprint(":".join(hx.upper()[i:i + 2] for i in range(0, 64, 2))) == hx
    with pytest.raises(ValueError):
        normalize_fingerprint("abc")
    with pytest.raises(ValueError):
        LabelInnEdge(scheme="https")
    assert LabelInnEdge(tls_sha256=hx).scheme == "https"
    assert LabelInnEdge().base_url == "http://127.0.0.1:6631"


def test_from_descriptor(tmp_path):
    tls = tmp_path / "tls.json"
    tls.write_text(json.dumps({"version": 1, "host": "127.0.0.1", "port": 7001,
                               "authToken": "t", "scheme": "https", "tlsSha256": "cd" * 32}))
    e = LabelInnEdge.from_descriptor(str(tls))
    assert e.base_url == "https://127.0.0.1:7001"
    assert e.tls_sha256 == "cd" * 32 and e.token == "t"
    plain = tmp_path / "plain.json"
    plain.write_text(json.dumps({"version": 1, "host": "127.0.0.1", "port": 7002}))
    assert LabelInnEdge.from_descriptor(str(plain)).base_url == "http://127.0.0.1:7002"
    with pytest.raises(FileNotFoundError):
        LabelInnEdge.from_descriptor(str(tmp_path / "missing.json"))


class _Handler(http.server.BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):  # silence
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode() if n else ""
        type(self).seen.append({"method": self.command, "path": self.path,
                                "auth": self.headers.get("Authorization"),
                                "ctype": self.headers.get("Content-Type"), "body": body})
        if self.path == "/local/v1/health":
            return self._send(200, {"status": "ok"})
        if self.headers.get("Authorization") != "Bearer tok":
            return self._send(401, {"error": "Authorization required"})
        if self.command == "POST" and self.path == "/local/v1/print/jobs":
            return self._send(202, {"jobId": "j1", "status": "accepted"})
        if self.path.startswith("/local/v1/fleet/printers"):
            return self._send(200, {"printers": [], "count": 0})
        return self._send(404, {"error": "Not found"})

    do_GET = _handle
    do_POST = _handle


def _serve(context=None):
    _Handler.seen = []
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    if context is not None:
        srv.socket = context.wrap_socket(srv.socket, server_side=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def test_plain_http_still_works():
    srv = _serve()
    try:
        edge = LabelInnEdge(port=srv.server_address[1], token="tok")
        r = edge.print({"printerId": "p1", "payloadType": "zpl", "payloadData": "^XA^XZ"})
        assert r == {"jobId": "j1", "status": "accepted"}
        assert _Handler.seen[0]["ctype"] == "application/json"
        edge.list_printers(include_peers=False)
        assert _Handler.seen[1]["path"] == "/local/v1/fleet/printers?include_peers=false"
        with pytest.raises(LabelInnEdgeError) as ei:
            LabelInnEdge(port=srv.server_address[1], token="nope").list_printers()
        assert ei.value.status == 401
    finally:
        srv.shutdown()


@pytest.fixture(scope="module")
def cert(tmp_path_factory):
    if not shutil.which("openssl"):
        pytest.skip("openssl not installed")
    d = tmp_path_factory.mktemp("edgecert")
    key, crt = str(d / "key.pem"), str(d / "cert.pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                    "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", key, "-out", crt,
                    "-days", "1", "-subj", "/CN=LabelInn Edge"],
                   check=True, capture_output=True, env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    der = ssl.PEM_cert_to_DER_cert(open(crt).read())
    return {"key": key, "cert": crt, "sha256": hashlib.sha256(der).hexdigest()}


def _tls_context(cert):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert["cert"], cert["key"])
    return ctx


def test_https_with_right_pin(cert):
    srv = _serve(_tls_context(cert))
    try:
        edge = LabelInnEdge(port=srv.server_address[1], token="tok", tls_sha256=cert["sha256"])
        assert edge.health() == {"status": "ok"}
        assert edge.print({"printerId": "p1", "payloadType": "zpl"})["jobId"] == "j1"
        assert _Handler.seen[1]["auth"] == "Bearer tok"
    finally:
        srv.shutdown()


def test_wrong_pin_sends_nothing(cert):
    srv = _serve(_tls_context(cert))
    try:
        edge = LabelInnEdge(port=srv.server_address[1], token="tok", tls_sha256="00" * 32)
        with pytest.raises(LabelInnEdgePinError) as ei:
            edge.print({"printerId": "p1", "payloadType": "zpl", "payloadData": "SECRET"})
        assert ei.value.actual == cert["sha256"]
        assert _Handler.seen == []
    finally:
        srv.shutdown()
