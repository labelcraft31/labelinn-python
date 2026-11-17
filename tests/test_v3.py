"""3.0.0 surface: workflows, print history, supply alerts, signed triggers.

No network: the requests.Session is replaced by a recorder, so these assert
exactly what goes over the wire (method, path, query, body bytes, headers).
"""

import hashlib
import hmac
import json
from urllib.parse import parse_qs, urlparse

import pytest

from labelinn import LabelInn, __version__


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
        calls.append({"method": method, "url": url, "json": json, "data": data,
                      "headers": headers or {}})
        return _Resp({"data": {"ok": True}})

    client._http._session.request = fake_request
    return client, calls


def _path(call):
    return urlparse(call["url"]).path


def _query(call):
    return {k: v[0] for k, v in parse_qs(urlparse(call["url"]).query).items()}


def test_version_is_3():
    assert __version__ == "3.2.0"


def test_workflow_crud_paths(client_and_calls):
    client, calls = client_and_calls
    client.workflows.capabilities()
    client.workflows.list(limit=5)
    client.workflows.get("wf_1")
    client.workflows.create(name="Orders", nodes=[{"id": "n1"}], edges=[])
    client.workflows.replace("wf_1", {"name": "Orders", "nodes": [], "edges": []})
    client.workflows.update("wf_1", enabled=False)
    client.workflows.delete("wf_1")
    client.workflows.test("wf_1", row={"sku": "A-1"})
    assert [(c["method"], _path(c)) for c in calls] == [
        ("GET", "/v1/workflows/capabilities"),
        ("GET", "/v1/workflows"),
        ("GET", "/v1/workflows/wf_1"),
        ("POST", "/v1/workflows"),
        ("PUT", "/v1/workflows/wf_1"),
        ("PATCH", "/v1/workflows/wf_1"),
        ("DELETE", "/v1/workflows/wf_1"),
        ("POST", "/v1/workflows/wf_1/test"),
    ]
    assert _query(calls[1]) == {"limit": "5"}
    assert calls[3]["json"] == {"name": "Orders", "nodes": [{"id": "n1"}], "edges": [], "enabled": True}
    assert calls[5]["json"] == {"enabled": False}
    assert calls[7]["json"] == {"row": {"sku": "A-1"}}


def test_trigger_management(client_and_calls):
    client, calls = client_and_calls
    client.workflows.list_triggers("wf_1")
    client.workflows.create_trigger("wf_1", signed=True)
    client.workflows.delete_trigger("wf_1", "tok_9")
    assert [(c["method"], _path(c)) for c in calls] == [
        ("GET", "/v1/workflows/wf_1/triggers"),
        ("POST", "/v1/workflows/wf_1/triggers"),
        ("DELETE", "/v1/workflows/wf_1/triggers/tok_9"),
    ]
    assert calls[1]["json"] == {"signed": True}


def _server_verify(raw_body: bytes, secret: str, header: str) -> bool:
    """Mirror of functions/api/workflowTriggers.js verifySignature()."""
    expected = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header)


def test_fire_unsigned_sends_raw_json(client_and_calls):
    client, calls = client_and_calls
    client.workflows.fire("wf_1", "tok_9", {"sku": "A-1", "qty": 2})
    call = calls[0]
    assert (call["method"], _path(call)) == ("POST", "/v1/workflows/wf_1/trigger/tok_9")
    assert json.loads(call["data"]) == {"sku": "A-1", "qty": 2}
    assert "X-LabelInn-Signature" not in call["headers"]


def test_fire_signed_matches_server_check(client_and_calls):
    client, calls = client_and_calls
    client.workflows.fire("wf_1", "tok_9", {"sku": "Ä-1"}, secret="s3cret")
    call = calls[0]
    assert _server_verify(call["data"], "s3cret", call["headers"]["X-LabelInn-Signature"])
    assert not _server_verify(call["data"], "wrong", call["headers"]["X-LabelInn-Signature"])


def test_print_history_and_verification(client_and_calls):
    client, calls = client_and_calls
    client.audit.print_history(printer_id="prt_1", status="completed", limit=10)
    client.audit.print_history_entry("job_1")
    client.audit.print_artifacts("job_1")
    client.audit.print_artifact("job_1", "zpl", as_="url")
    client.audit.verify_print("job_1", expect_copies=2)
    client.audit.verify_chain(start_seq=1, end_seq=50)
    assert [(c["method"], _path(c)) for c in calls] == [
        ("GET", "/v1/audit/print-history"),
        ("GET", "/v1/audit/print-history/job_1"),
        ("GET", "/v1/audit/print-history/job_1/artifacts"),
        ("GET", "/v1/audit/print-history/job_1/artifacts/zpl"),
        ("GET", "/v1/audit/print-history/job_1/verify"),
        ("GET", "/v1/audit/verify-chain"),
    ]
    assert _query(calls[0]) == {"printerId": "prt_1", "status": "completed", "limit": "10"}
    assert _query(calls[3]) == {"as": "url"}
    assert _query(calls[4]) == {"expect_copies": "2"}
    assert _query(calls[5]) == {"start_seq": "1", "end_seq": "50"}


def test_fleet_and_design_additions(client_and_calls):
    client, calls = client_and_calls
    client.fleet.supply_alerts(state="low")
    client.designs.render_status("rnd_1")
    client.designs.replace_page_element("dsg_1", "pg_1", "el_1", x=10)
    assert [(c["method"], _path(c)) for c in calls] == [
        ("GET", "/v1/fleet/supply-alerts"),
        ("GET", "/v1/designs/renders/rnd_1"),
        ("PUT", "/v1/designs/dsg_1/pages/pg_1/elements/el_1"),
    ]
    assert _query(calls[0]) == {"state": "low"}


def test_list_keeps_pagination():
    client = LabelInn("sk_test_abc")

    def fake_request(method, url, **kw):
        return _Resp({"data": [{"id": "job_1"}], "pagination": {"has_more": True, "next_page_token": "job_1"}})

    client._http._session.request = fake_request
    jobs = client.print.list(limit=1)
    assert isinstance(jobs, list) and jobs[0]["id"] == "job_1"
    assert jobs.pagination == {"has_more": True, "next_page_token": "job_1"}
