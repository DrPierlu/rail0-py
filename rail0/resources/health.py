from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from .types import Health


class HealthResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def get(self) -> Health:
        """Whether the gateway is up, and its database, chain and contract counts."""
        return cast(Health, self._http.get("/health"))
