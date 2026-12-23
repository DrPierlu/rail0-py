from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..core.http import HttpClient
from ..core.path import path, query
from .requests import (
    CreatePayoutDestinationRequest,
    PaginatedResponse,
    UpdatePayoutDestinationRequest,
)
from .types import PayoutDestination, PayoutDestinationStatus, PayoutEvent, PayoutReserves

PAYOUT_DETAILS_CONFIRMATION_VERSION = "details_v1"
PAYOUT_DETAILS_CONFIRMATION = (
    "I have checked the address, network, token and minimum deposit on the venue's deposit page "
    "and confirm they are correct. Funds sent to a wrong address or network, or below the "
    "venue's minimum, may be permanently lost and cannot be recovered by rail0."
)
"""What ``confirm_details: True`` records. Show it, and send the flag once the merchant agreed."""


def _check(params: Mapping[str, Any], *, create: bool) -> None:
    """Refuse locally what the gateway would, so that the SDK never picks for the merchant."""
    label = params.get("label")
    if (label is None and create) or (label is not None and not label.strip()):
        raise ValueError("label required: name the destination (unique per account)")
    minimum, none = params.get("min_amount"), params.get("no_minimum") is True
    if minimum is not None and not minimum.strip():
        raise ValueError("min_amount may not be blank: send no_minimum: True when there is none")
    if minimum is not None and none:
        raise ValueError("send either min_amount or no_minimum: True, not both")
    if create and minimum is None and not none:
        raise ValueError(
            "state the venue's deposit minimum: min_amount (base units), "
            "or no_minimum: True when it has none"
        )


class PayoutDestinationsResource:
    """The deposit addresses the account cashes out to, each for ONE chain and ONE token.

    ``create`` it, send it a proof (``payouts.prepare`` with ``purpose: "proof"``), and
    ``confirm`` it once the venue credited the proof. Until then it takes no other payout.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        wallet_id: str | None = None,
        status: PayoutDestinationStatus | None = None,
        include_deleted: bool | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[PayoutDestination]:
        params = {
            "wallet_id": wallet_id,
            "status": status,
            "include_deleted": include_deleted,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[PayoutDestination],
            self._http.get_paginated("/payout_destinations" + query(params)),
        )

    def create(self, params: CreatePayoutDestinationRequest) -> PayoutDestination:
        """Register a destination for the session's own wallet. One per token and chain (409)."""
        _check(params, create=True)
        return cast(PayoutDestination, self._http.post("/payout_destinations", params))

    def get(self, id: str) -> PayoutDestination:
        return cast(PayoutDestination, self._http.get(path("/payout_destinations/{}", id)))

    def update(self, id: str, params: UpdatePayoutDestinationRequest) -> PayoutDestination:
        """Change the label, the minimum or ``active``.

        A new minimum needs ``confirm_details: True``, and above the proof's amount it takes the
        verification away.
        """
        _check(params, create=False)
        return cast(
            PayoutDestination, self._http.patch(path("/payout_destinations/{}", id), params)
        )

    def delete(self, id: str) -> PayoutDestination:
        """Remove it from the lists. Its payouts and events stay readable."""
        return cast(PayoutDestination, self._http.delete(path("/payout_destinations/{}", id)))

    def reserves(self, id: str) -> PayoutReserves:
        """What a payout would keep back in the wallet now, and what is ``available``."""
        return cast(PayoutReserves, self._http.get(path("/payout_destinations/{}/reserves", id)))

    def confirm(self, id: str) -> PayoutDestination:
        """State that the VENUE credited the proof: check there, not on chain."""
        return cast(
            PayoutDestination, self._http.post(path("/payout_destinations/{}/confirm", id), {})
        )

    def events(
        self, id: str, *, page: int | None = None, per_page: int | None = None
    ) -> PaginatedResponse[PayoutEvent]:
        """The audit trail of the destination and its payouts, newest first."""
        route = path("/payout_destinations/{}/events", id)
        return cast(
            PaginatedResponse[PayoutEvent],
            self._http.get_paginated(route + query({"page": page, "per_page": per_page})),
        )
