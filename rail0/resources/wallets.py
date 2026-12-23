from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from ..core.path import path, query
from .requests import (
    AddWalletTokenRequest,
    CreateWalletRequest,
    PaginatedResponse,
    UpdateWalletRequest,
)
from .types import Wallet, WalletBalances, WalletTokenHolding, WalletWithTokens


class WalletsResource:
    """An account's wallets, and the tokens each accepts.

    Reads cover the whole account. A session writes only to the wallet it signed in with (403
    ``not_your_wallet``).
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        account_id: str,
        *,
        chain_id: int | None = None,
        token_symbol: str | None = None,
        active: bool | None = None,
        default: bool | None = None,
        token_active: bool | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[WalletWithTokens]:
        """``default`` and ``token_active`` filter the nested tokens, not the wallets."""
        params = {
            "chain_id": chain_id,
            "token_symbol": token_symbol,
            "active": active,
            "default": default,
            "token_active": token_active,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[WalletWithTokens],
            self._http.get_paginated(path("/accounts/{}/wallets", account_id) + query(params)),
        )

    def get(self, account_id: str, id_or_address: str) -> Wallet:
        return cast(
            Wallet, self._http.get(path("/accounts/{}/wallets/{}", account_id, id_or_address))
        )

    def create(self, account_id: str, params: CreateWalletRequest) -> Wallet:
        """Add a wallet, with a proof from ``auth.prove_address``.

        CURRENTLY UNAVAILABLE: the gateway answers 403 ``wallet_add_unavailable`` to everyone.
        """
        return cast(Wallet, self._http.post(path("/accounts/{}/wallets", account_id), params))

    def update(self, account_id: str, id: str, params: UpdateWalletRequest) -> Wallet:
        """Change the label or ``active``.

        The only active wallet cannot be switched off (422 ``last_active_wallet``). A
        deactivated wallet's own session may switch it back on, unless an operator switched it
        off (403 ``wallet_deactivated_by_operator``).
        """
        return cast(
            Wallet, self._http.patch(path("/accounts/{}/wallets/{}", account_id, id), params)
        )

    def delete(self, account_id: str, id: str) -> None:
        """Deactivate a wallet, as ``update`` with ``active: False``."""
        self._http.delete(path("/accounts/{}/wallets/{}", account_id, id))

    def balances(
        self,
        account_id: str,
        id: str,
        *,
        chain_id: int | None = None,
        token_symbol: str | None = None,
    ) -> WalletBalances:
        """The live on-chain balances."""
        params = {"chain_id": chain_id, "token_symbol": token_symbol}
        route = path("/accounts/{}/wallets/{}/balances", account_id, id)
        return cast(WalletBalances, self._http.get(route + query(params)))

    # `token_id` below is the TOKEN's id, as in WalletTokenHolding, not the holding's.

    def add_token(
        self, account_id: str, id: str, params: AddWalletTokenRequest
    ) -> WalletTokenHolding:
        """Accept a token. A disabled one is switched back on. Without any token a wallet
        cannot be paid (422 ``unsupported_payment_method``)."""
        route = path("/accounts/{}/wallets/{}/tokens", account_id, id)
        return cast(WalletTokenHolding, self._http.post(route, params))

    def remove_token(self, account_id: str, id: str, token_id: str) -> None:
        """Stop accepting a token. The default one goes last (422 ``default_payment_method``)."""
        self._http.delete(path("/accounts/{}/wallets/{}/tokens/{}", account_id, id, token_id))

    def enable_token(self, account_id: str, id: str, token_id: str) -> WalletTokenHolding:
        """Switch an EXISTING token back on. 404 when there is none: use ``add_token``."""
        route = path("/accounts/{}/wallets/{}/tokens/{}/enable", account_id, id, token_id)
        return cast(WalletTokenHolding, self._http.patch(route))

    def disable_token(self, account_id: str, id: str, token_id: str) -> WalletTokenHolding:
        """As ``remove_token``, returning the holding."""
        route = path("/accounts/{}/wallets/{}/tokens/{}/disable", account_id, id, token_id)
        return cast(WalletTokenHolding, self._http.patch(route))
