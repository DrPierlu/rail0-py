from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from ..core.path import query
from .types import PaymentMethodWallet

PaymentMethodWallets = list[PaymentMethodWallet]


class PaymentMethodsResource:
    """What a merchant accepts, as a buyer sees it. No session needed."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self, *, account_id: str | None = None, address: str | None = None
    ) -> PaymentMethodWallets:
        """The merchant's active wallets, each with its active ``tokens``.

        Pass EXACTLY ONE filter: ``account_id`` for all its wallets, ``address`` for one. Pay by
        the wallet's ``address`` (the ``payee``) and the token's ``chain_id`` and ``address``.
        """
        if (account_id is None) == (address is None):
            raise ValueError("pass exactly one of account_id and address")
        params = {"account_id": account_id, "address": address}
        return cast(PaymentMethodWallets, self._http.get("/payment_methods" + query(params)))
