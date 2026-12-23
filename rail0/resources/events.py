from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from ..core.http import HttpClient
from ..core.path import query
from .requests import PaginatedResponse
from .types import Event, WebhookTopic


class EventsResource:
    """The account's events as a feed to POLL, whether or not a webhook subscribes to them."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        after: str | None = None,
        since: str | None = None,
        topic: WebhookTopic | Sequence[WebhookTopic] | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Event]:
        """A page of events, OLDEST FIRST, starting right after the event ``after``.

        Keep the ``id`` of the last event handled and pass it as ``after``. While
        ``meta["next_cursor"]`` is there, more are waiting. ``since`` (ISO-8601) is for a first
        call that does not want the backlog. Events are kept 30 days, and carry the same ``id``
        as their webhook deliveries.
        """
        params = {"after": after, "since": since, "topic": topic, "per_page": per_page}
        return cast(PaginatedResponse[Event], self._http.get_paginated("/events" + query(params)))
