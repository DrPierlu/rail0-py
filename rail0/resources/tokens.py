from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from ..core.path import query
from .types import Token

Tokens = list[Token]


class TokensResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        chain_id: int | None = None,
        symbol: str | None = None,
        active: bool | None = None,
    ) -> Tokens:
        """The gateway's tokens, RETIRED ones included: old payments still refer to them.

        Pass ``active=True`` to offer only what a new payment can use.
        """
        params = {"chain_id": chain_id, "symbol": symbol, "active": active}
        return cast(Tokens, self._http.get("/tokens" + query(params)))
