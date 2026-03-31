"""Webhook signature verification utilities."""

import hashlib
import hmac


def verify_signature(payload: str, signature: str, secret: str) -> bool:
    """Verify a LabelInn webhook signature.

    Args:
        payload: The raw request body as a string.
        signature: The value of the ``X-LabelInn-Signature`` header.
        secret: Your webhook signing secret.

    Returns:
        ``True`` if the signature is valid.

    Example::

        from labelinn.webhooks import verify_signature

        # In your Flask/Django/FastAPI handler:
        is_valid = verify_signature(
            payload=request.body.decode(),
            signature=request.headers["X-LabelInn-Signature"],
            secret="whsec_xxxxx",
        )
    """
    expected = hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    # Strip the "sha256=" prefix if present
    sig = signature.removeprefix("sha256=") if signature.startswith("sha256=") else signature

    return hmac.compare_digest(sig, expected)
