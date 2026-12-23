from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, cast

from ..core.error import PayoutSubmitError
from ..core.http import HttpClient
from ..core.path import path, query
from ..crypto import PrivateKey
from ..signing import sign_payout_transaction
from ..tx_verify import RefusedToSignError
from .requests import (
    PaginatedResponse,
    PreparePayoutRequest,
    SubmitByHashRequest,
    SubmitTransactionRequest,
)
from .types import Payout, PayoutEvent, PayoutPurpose, PayoutStatus


class PayoutsResource:
    """Transfers from the account's wallets to its payout destinations.

    The gateway builds the transfer and the merchant's wallet signs it: use
    ``prepare_and_submit``, or broadcast it from the wallet and report it with
    ``submit_by_hash``. One pending payout per destination: once signed it is resent, never
    prepared again (409 ``payout_already_signed``).
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        destination_id: str | None = None,
        wallet_id: str | None = None,
        status: PayoutStatus | Sequence[PayoutStatus] | None = None,
        purpose: PayoutPurpose | None = None,
        created_from: str | None = None,
        created_to: str | None = None,
        after: str | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Payout]:
        """Newest first. Pages by number or by cursor, as ``payments.list``."""
        params = {
            "destination_id": destination_id,
            "wallet_id": wallet_id,
            "status": status,
            "purpose": purpose,
            "created_from": created_from,
            "created_to": created_to,
            "after": after,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(PaginatedResponse[Payout], self._http.get_paginated("/payouts" + query(params)))

    def get(self, id: str) -> Payout:
        return cast(Payout, self._http.get(path("/payouts/{}", id)))

    def events(
        self, id: str, *, page: int | None = None, per_page: int | None = None
    ) -> PaginatedResponse[PayoutEvent]:
        """The audit trail, newest first."""
        route = path("/payouts/{}/events", id) + query({"page": page, "per_page": per_page})
        return cast(PaginatedResponse[PayoutEvent], self._http.get_paginated(route))

    def prepare(self, params: PreparePayoutRequest) -> Payout:
        """Build the unsigned transfer. Sign it with ``sign_payout_transaction``."""
        return cast(Payout, self._http.post("/payouts/prepare", params))

    def submit(self, id: str, params: SubmitTransactionRequest) -> Payout:
        """Hand over the signed transfer. After a 502 it is stored but not sent: ``resend``."""
        return cast(Payout, self._http.post(path("/payouts/{}/submit", id), params))

    def resend(self, id: str) -> Payout:
        """Broadcast the stored transfer again. Same bytes, so it cannot pay twice."""
        return cast(Payout, self._http.post(path("/payouts/{}/resend", id), {}))

    def cancel(self, id: str) -> Payout:
        """Cancel a pending payout that is not signed yet."""
        return cast(Payout, self._http.post(path("/payouts/{}/cancel", id), {}))

    def submit_by_hash(self, id: str, params: SubmitByHashRequest) -> Payout:
        """Report a transfer the wallet broadcast itself."""
        return cast(Payout, self._http.post(path("/payouts/{}/submitted", id), params))

    def sign_and_submit(
        self,
        payout: Payout,
        private_key: PrivateKey,
        *,
        destination: Mapping[str, Any] | None = None,
        amount: str | None = None,
        decimals: int | None = None,
        max_amount: str | None = None,
    ) -> Payout:
        """Check, sign and submit a prepared payout.

        The arguments are what the transfer is checked against, before the key touches it: see
        ``verify_payout_transaction``.
        """
        signed = sign_payout_transaction(
            payout.get("unsigned_transaction"),
            private_key,
            payout=payout,
            destination=destination,
            amount=amount,
            decimals=decimals,
            max_amount=max_amount,
        )
        return self.submit(payout["id"], {"signed_transaction": signed})

    def prepare_and_submit(
        self,
        params: PreparePayoutRequest,
        private_key: PrivateKey,
        *,
        destination: Mapping[str, Any] | None = None,
        decimals: int | None = None,
        max_amount: str | None = None,
    ) -> Payout:
        """Prepare, check, sign and submit a payout.

        It is held to ``params``: the destination, the purpose and a decimal ``amount``, which
        needs the token's ``decimals`` from your own records. For ``"all"`` or a proof the
        gateway decides the amount: cap it with ``max_amount``. Pass ``destination`` to check
        the chain, the token and the address too.

        Raises PayoutSubmitError when the submit fails: the transfer may be on its way, so look
        at that payout before sending another one.
        """
        payout = self.prepare(params)
        if payout.get("destination_id") != params["destination_id"]:
            raise RefusedToSignError(
                f"refusing to sign: the gateway prepared a payout to destination "
                f"{payout.get('destination_id')}, not {params['destination_id']}"
            )
        purpose = params.get("purpose", "payout")
        if payout.get("purpose") != purpose:
            raise RefusedToSignError(
                f"refusing to sign: the gateway prepared a {payout.get('purpose')}, not a {purpose}"
            )
        signed = sign_payout_transaction(
            payout.get("unsigned_transaction"),
            private_key,
            payout=payout,
            destination=destination,
            amount=params.get("amount"),
            decimals=decimals,
            max_amount=max_amount,
        )
        try:
            return self.submit(payout["id"], {"signed_transaction": signed})
        except Exception as err:
            raise PayoutSubmitError(payout["id"], err) from err
