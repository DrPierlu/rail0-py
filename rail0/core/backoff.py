"""How long to wait before retrying a request the gateway rate-limited."""

from __future__ import annotations

import math
import random


def throttle_delay(
    *,
    retry_after: float | None,
    attempt: int,
    base: float,
    cap: float,
    jitter: float | None = None,
) -> float:
    """Return the wait in seconds. Same rules as the other rail0 SDKs.

    A wait the server asked for is honored in full (up to ``cap``) and the jitter is ADDED:
    scaling it down would retry inside the window and earn a second 429. The jitter is there
    because callers sharing one session are told the same time and would wake together.

    Without an instruction (absent, zero or negative: a ``Retry-After: 0`` taken literally
    is a burst of requests against the limiter), the wait is the exponential backoff with
    equal jitter: half fixed, half random, so that it never gets close to zero.

    Args:
        retry_after: the ``Retry-After`` header, in seconds.
        attempt: 1 for the first retry, 2 for the second, and so on.
        base: the backoff's first delay, in seconds.
        cap: the longest wait to allow, in seconds.
        jitter: randomness in [0, 1), for tests. Drawn when omitted.
    """
    rand = random.random() if jitter is None else jitter
    if retry_after is not None and math.isfinite(retry_after) and retry_after > 0:
        return min(retry_after, cap) + rand * base
    full: float = base * 2 ** (attempt - 1)
    return min(full / 2 + (full / 2) * rand, cap)
