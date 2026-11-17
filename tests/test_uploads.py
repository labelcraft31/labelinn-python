"""UNIFIED PRINTERS R3: large files (PDF / images up to 25 MB) through
POST /print/uploads. Offline: API calls and the storage PUT are recorded."""

import base64
import hashlib
from urllib.parse import urlparse

import pytest

from labelinn import LabelInn, LabelInnError
from labelinn.resources import MAX_UPLOAD_BYTES, sniff_content_type

UPLOAD_ID = "up_" + "a" * 32
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class _Resp:
    ok = True
    status_code = 201
    headers = {}
    text = ""

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture
def harness(monkeypatch):
    client = LabelInn("sk_test_abc")
    calls = []
    slot_headers = {}

    def fake_session_request(method, url, json=None, data=None, headers=None, timeout=None):
        calls.append({"method": method, "url": url, "json": json, "headers": headers or {},
                      "session": True})
        path = urlparse(url).path
        if path == "/v1/print/uploads":
            return _Resp({"data": {
                "upload_id": UPLOAD_ID, "upload_url": "https://storage.example/put?sig=1",
                "method": "PUT", "headers": dict(slot_headers), "expires_at": "x",
                "max_bytes": 26214400, "max_pdf_pages": 200,
            }})
        if path == "/v1/print/jobs":
            return _Resp({"data": {"id": "job_9", "upload_id": UPLOAD_ID, "file_kind": "png"}})
        return _Resp({"data": {"ok": True}})

    def fake_put(method, url, data=None, headers=None, auth=None, timeout=None):
        calls.append({"method": method, "url": url, "data": data, "headers": headers or {},
                      "auth": auth, "session": False})
        return _Resp(None)

    client._http._session.request = fake_session_request
    monkeypatch.setattr("labelinn.http_client.requests.request", fake_put)
    return client, calls, slot_headers


def _route(call):
    u = urlparse(call["url"])
    return f"{call['method']} {u.netloc}{u.path}"


def test_small_file_goes_inline(harness):
    client, calls, _ = harness
    png = PNG_MAGIC + b"\x07" * 1000
    client.print.print_file("prt_1", png, copies=2, media_width_mm=100, media_height_mm=150)
    assert [_route(c) for c in calls] == ["POST labelinn.com/v1/print/jobs"]
    assert calls[0]["json"] == {
        "printer_id": "prt_1", "payload_type": "image",
        "payload_data": base64.b64encode(png).decode("ascii"),
        "copies": 2, "media_width_mm": 100, "media_height_mm": 150,
    }


def test_exactly_500kb_of_base64_is_inline(harness):
    client, calls, _ = harness
    client.print.print_file("prt_1", b"\x01" * 384000)  # ceil(384000/3)*4 = 512000
    assert [_route(c) for c in calls] == ["POST labelinn.com/v1/print/jobs"]
    assert len(calls[0]["json"]["payload_data"]) == 512000


def test_big_file_is_uploaded_then_printed_by_upload_id(harness):
    client, calls, slot_headers = harness
    big = PNG_MAGIC + b"\x03" * (600 * 1024)
    slot_headers.update({
        "Content-Type": "image/png",
        "x-goog-content-length-range": f"{len(big)},{len(big)}",
        "x-goog-if-generation-match": "0",
    })
    job = client.print.print_file("prt_1", big, copies=3, office={"sheet": "a4-1"},
                                  idempotency_key="k1")
    assert [_route(c) for c in calls] == [
        "POST labelinn.com/v1/print/uploads",
        "PUT storage.example/put",
        "POST labelinn.com/v1/print/jobs",
    ]
    assert calls[0]["json"] == {
        "content_type": "image/png", "size_bytes": len(big),
        "sha256": hashlib.sha256(big).hexdigest(),
    }
    put = calls[1]
    assert put["session"] is False  # not the API session (which carries the key)
    assert put["headers"] == slot_headers
    assert not any(k.lower() == "authorization" for k in put["headers"])
    assert put["data"] == big
    assert calls[2]["json"] == {
        "printer_id": "prt_1", "payload_type": "image", "upload_id": UPLOAD_ID,
        "copies": 3, "office": {"sheet": "a4-1"},
    }
    assert calls[2]["headers"].get("X-Idempotency-Key") == "k1"
    assert job["file_kind"] == "png"


def test_over_25mb_refused_locally(harness):
    client, calls, _ = harness
    huge = b"%PDF-" + b"\x00" * (MAX_UPLOAD_BYTES - 4)
    assert len(huge) == MAX_UPLOAD_BYTES + 1
    with pytest.raises(LabelInnError) as e:
        client.print.upload_file(huge)
    assert e.value.code == "PAYLOAD_TOO_LARGE"
    with pytest.raises(LabelInnError):
        client.print.print_file("prt_1", huge)
    assert calls == []


def test_print_file_from_path_uses_file_name(harness, tmp_path):
    client, calls, slot_headers = harness
    slot_headers["Content-Type"] = "application/pdf"
    p = tmp_path / "invoice.pdf"
    p.write_bytes(b"%PDF-1.7\n" + b"\x00" * (600 * 1024))
    client.print.print_file("prt_1", str(p))
    assert calls[0]["json"]["content_type"] == "application/pdf"
    assert calls[0]["json"]["file_name"] == "invoice.pdf"


def test_create_and_get_upload_paths(harness):
    client, calls, _ = harness
    client.print.create_upload("application/pdf", 10, "f" * 64, "a.pdf")
    client.print.get_upload("up_1")
    assert [_route(c) for c in calls] == [
        "POST labelinn.com/v1/print/uploads",
        "GET labelinn.com/v1/print/uploads/up_1",
    ]
    assert calls[0]["json"] == {
        "content_type": "application/pdf", "size_bytes": 10, "sha256": "f" * 64, "file_name": "a.pdf",
    }


def test_create_passes_upload_id(harness):
    client, calls, _ = harness
    client.print.create(printer_id="prt_1", payload_type="image", upload_id=UPLOAD_ID)
    assert calls[0]["json"] == {"printer_id": "prt_1", "payload_type": "image", "upload_id": UPLOAD_ID}


@pytest.mark.parametrize("head,expected", [
    (b"%PDF-1.7", "application/pdf"),
    (PNG_MAGIC, "image/png"),
    (b"\xff\xd8\xff\xe0", "image/jpeg"),
    (b"GIF89a", "image/gif"),
    (b"BM\x00\x00", "image/bmp"),
    (b"RIFF\x00\x00\x00\x00WEBP", "image/webp"),
    (b"II*\x00", "image/tiff"),
    (b"MM\x00*", "image/tiff"),
    (b"hello", None),
])
def test_sniff_content_type(head, expected):
    assert sniff_content_type(head) == expected
