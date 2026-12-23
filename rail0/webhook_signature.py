"""Verification of the signature the gateway puts on every webhook delivery.

A delivery carries ``X-Rail0-Topic``, ``X-Rail0-Timestamp`` (unix seconds) and
``X-Rail0-Signature``: the hex HMAC-SHA256 of ``"{timestamp}.{body}"`` under the webhook's
``shared_secret``. For a while after ``webhooks.rotate_secret`` it also carries
``X-Rail0-Signature-Previous``, the same digest under the replaced secret.
"""

from __future__ import annotations

import hashlib
import hmac
import time

WEBHOOK_TOPIC_HEADER = "X-Rail0-Topic"
WEBHOOK_TIMESTAMP_HEADER = "X-Rail0-Timestamp"
WEBHOOK_SIGNATURE_HEADER = "X-Rail0-Signature"
WEBHOOK_SIGNATURE_PREVIOUS_HEADER = "X-Rail0-Signature-Previous"
"""Only after a rotation. Check it when the main header fails under the secret you deployed."""

WEBHOOK_TOLERANCE_SECONDS = 300
"""Accepted clock skew, in either direction. Same as the gateway's."""


def verify_webhook_signature(
    *,
    body: str | bytes,
    signature: str | None,
    timestamp: str | int | None,
    secret: str,
    tolerance: int = WEBHOOK_TOLERANCE_SECONDS,
    now: float | None = None,
) -> bool:
    """Whether a delivery is authentic and fresh.

    Never raises: on a public endpoint a spoofed request is expected, and the only answer to
    every failure is a 401. A stale timestamp fails even with a good digest, otherwise a
    captured delivery could be replayed forever.

    Args:
        body: the RAW request body, as received. Verify before parsing: a re-serialized
            object has another digest.
        signature: the ``X-Rail0-Signature`` header.
        timestamp: the ``X-Rail0-Timestamp`` header.
        secret: the webhook's ``shared_secret``.
        tolerance: accepted clock skew in seconds.
        now: the clock, for tests.
    """
    # With a blank secret anyone can compute the digest.
    if not secret or not signature or timestamp is None:
        return False
    try:
        seconds = int(str(timestamp).strip())
    except ValueError:
        return False
    if abs((time.time() if now is None else now) - seconds) > tolerance:
        return False
    expected = expected_webhook_signature(body, timestamp, secret)
    # Compared as bytes: compare_digest raises on a non-ASCII str, which a header can carry.
    given = signature.strip().lower().encode("utf-8", "surrogateescape")
    return hmac.compare_digest(given, expected.encode())


def expected_webhook_signature(body: str | bytes, timestamp: str | int, secret: str) -> str:
    """The signature the gateway would send for this timestamp and body. For debugging."""
    raw = body.encode() if isinstance(body, str) else body
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + raw, hashlib.sha256).hexdigest()
