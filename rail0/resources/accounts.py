from __future__ import annotations

from typing import cast

from ..core.http import HttpClient
from ..core.path import path
from .requests import UpdateAccountRequest
from .types import Account


class AccountsResource:
    """The merchant's own account. Another account's id is 403 ``not_your_account``."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def get(self, account_id: str) -> Account:
        return cast(Account, self._http.get(path("/accounts/{}", account_id)))

    def update(self, account_id: str, params: UpdateAccountRequest) -> Account:
        """Change at least one field. A name or an email already in use is a 409."""
        return cast(Account, self._http.patch(path("/accounts/{}", account_id), params))
