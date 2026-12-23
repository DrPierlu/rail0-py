from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from ..core.http import HttpClient
from ..core.path import query
from .types import Blockchain

Blockchains = list[Blockchain]


class ChainsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self, *, network_type: str | None = None, symbol: str | None = None) -> Blockchains:
        """The active blockchains. ``network_type``: ``"testnet"`` or ``"mainnet"``."""
        params = {"network_type": network_type, "symbol": symbol}
        return cast(Blockchains, self._http.get("/blockchains" + query(params)))


def resolve_chain(blockchains: Sequence[Blockchain], ref: str | int) -> Blockchain:
    """Pick one chain of ``chains.list()`` by chain id or by slug (``"arc"``, any case).

    Raises ValueError when nothing matches, and when a slug matches a testnet and a mainnet.
    """
    raw = str(ref).strip()
    if not raw:
        raise ValueError("resolve_chain: empty chain reference")
    by_id = raw.isascii() and raw.isdigit()
    matches = [
        b
        for b in blockchains
        if (b.get("chain_id") == int(raw) if by_id else b.get("slug", "").lower() == raw.lower())
    ]
    if len(matches) == 1:
        return matches[0]
    if matches:
        which = ", ".join(f"{b.get('chain_id')} ({b.get('network_type')})" for b in matches)
        raise ValueError(
            f'resolve_chain: "{raw}" is ambiguous, it matches chains {which}: '
            "filter the list by network_type or pass the chain id"
        )
    slugs = ", ".join(sorted({b["slug"] for b in blockchains if b.get("slug")})) or "(none)"
    kind = "chain id" if by_id else "slug"
    raise ValueError(f'resolve_chain: no chain matches {kind} "{raw}". Available slugs: {slugs}')
