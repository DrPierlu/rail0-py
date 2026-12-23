from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from ..core.path import query
from .requests import PaginatedResponse
from .types import Dispute, DisputeStatus


class DisputesResource:
    """Every dispute of the caller's payments. One payment's own: ``payments.disputes``."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        status: DisputeStatus | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Dispute]:
        """Open and closed disputes, each with its ``payment`` embedded."""
        params = {"status": status, "sort": sort, "page": page, "per_page": per_page}
        return cast(
            PaginatedResponse[Dispute], self._http.get_paginated("/disputes" + query(params))
        )
