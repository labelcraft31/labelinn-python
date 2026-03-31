"""Basic tests for the LabelInn Python SDK."""

import pytest

from labelinn import LabelInn, LabelInnError, RateLimitError, __version__


class TestClientInit:
    def test_requires_api_key(self):
        with pytest.raises(ValueError, match="api_key is required"):
            LabelInn("")

    def test_requires_valid_prefix(self):
        with pytest.raises(ValueError, match="must start with sk_live_ or sk_test_"):
            LabelInn("invalid_key_123")

    def test_accepts_test_key(self):
        client = LabelInn("sk_test_xxxxx")
        assert client.is_test_mode is True

    def test_accepts_live_key(self):
        client = LabelInn("sk_live_xxxxx")
        assert client.is_test_mode is False

    def test_has_all_resources(self):
        client = LabelInn("sk_test_xxxxx")
        assert hasattr(client, "print")
        assert hasattr(client, "fleet")
        assert hasattr(client, "designs")
        assert hasattr(client, "webhooks")

    def test_custom_base_url(self):
        client = LabelInn("sk_test_xxxxx", base_url="https://custom.example.com/v1")
        assert client._http.base_url == "https://custom.example.com/v1"

    def test_custom_timeout(self):
        client = LabelInn("sk_test_xxxxx", timeout=60)
        assert client._http.timeout == 60


class TestErrors:
    def test_labelinn_error(self):
        err = LabelInnError(404, "NOT_FOUND", "Printer not found")
        assert err.status == 404
        assert err.code == "NOT_FOUND"
        assert str(err) == "Printer not found"

    def test_rate_limit_error(self):
        err = RateLimitError(429, "RATE_LIMIT_EXCEEDED", "Too many requests", 60)
        assert err.status == 429
        assert err.retry_after == 60
        assert isinstance(err, LabelInnError)


class TestVersion:
    def test_version_is_string(self):
        assert isinstance(__version__, str)
        assert "." in __version__


class TestWebhookVerification:
    def test_verify_valid_signature(self):
        import hashlib
        import hmac

        from labelinn.webhooks import verify_signature

        secret = "test_secret_123"
        payload = '{"event":"test.ping"}'
        sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()

        assert verify_signature(payload, sig, secret) is True
        assert verify_signature(payload, f"sha256={sig}", secret) is True

    def test_verify_invalid_signature(self):
        from labelinn.webhooks import verify_signature

        assert verify_signature('{"test":true}', "invalid_sig", "secret") is False
