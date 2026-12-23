from __future__ import annotations

from typing import Literal, TypedDict, cast

from ..core.http import HttpClient
from ..core.path import path, query
from .requests import CreateWebhookRequest, PaginatedResponse, UpdateWebhookRequest
from .types import (
    CircuitState,
    EventCallback,
    EventCallbackStatus,
    Webhook,
    WebhookTestResult,
    WebhookTopic,
    WebhookWithSecret,
)


class RedeliverResult(TypedDict):
    status: Literal["queued"]


class WebhooksResource:
    """The account's webhooks. Check a delivery with ``verify_webhook_signature``."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        topic: WebhookTopic | None = None,
        active: bool | None = None,
        circuit_state: CircuitState | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Webhook]:
        """``topic``: the webhooks that INCLUDE it."""
        params = {
            "topic": topic,
            "active": active,
            "circuit_state": circuit_state,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[Webhook], self._http.get_paginated("/webhooks" + query(params))
        )

    def create(self, params: CreateWebhookRequest) -> WebhookWithSecret:
        """The ``shared_secret`` is shown only here and by ``rotate_secret``."""
        return cast(WebhookWithSecret, self._http.post("/webhooks", params))

    def get(self, id: str) -> Webhook:
        return cast(Webhook, self._http.get(path("/webhooks/{}", id)))

    def update(self, id: str, params: UpdateWebhookRequest) -> Webhook:
        return cast(Webhook, self._http.patch(path("/webhooks/{}", id), params))

    def delete(self, id: str) -> None:
        self._http.delete(path("/webhooks/{}", id))

    def enable(self, id: str) -> Webhook:
        """Undo ``disable``. An open circuit stays open: see ``reset_circuit``."""
        return cast(Webhook, self._http.put(path("/webhooks/{}/enable", id)))

    def disable(self, id: str) -> Webhook:
        return cast(Webhook, self._http.put(path("/webhooks/{}/disable", id)))

    def rotate_secret(self, id: str) -> WebhookWithSecret:
        """Issue a new secret. For a while deliveries are signed with the old one too, in
        ``X-Rail0-Signature-Previous``."""
        return cast(WebhookWithSecret, self._http.put(path("/webhooks/{}/rotate_secret", id)))

    def reset_circuit(self, id: str) -> Webhook:
        """Close the circuit breaker and enable the webhook."""
        return cast(Webhook, self._http.put(path("/webhooks/{}/reset_circuit", id)))

    def test(self, id: str) -> WebhookTestResult:
        """Send a test event now. A refusal is not an exception: read ``delivered``."""
        return cast(WebhookTestResult, self._http.post(path("/webhooks/{}/test", id), {}))

    def event_callbacks(
        self,
        id: str,
        *,
        status: EventCallbackStatus | None = None,
        topic: WebhookTopic | None = None,
        payment_id: str | None = None,
        response_code: str | None = None,
        since: str | None = None,
        until: str | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[EventCallback]:
        """The delivery attempts. ``since`` and ``until`` are ISO-8601."""
        params = {
            "status": status,
            "topic": topic,
            "payment_id": payment_id,
            "response_code": response_code,
            "since": since,
            "until": until,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[EventCallback],
            self._http.get_paginated(path("/webhooks/{}/event_callbacks", id) + query(params)),
        )

    def redeliver(self, id: str, callback_id: str) -> RedeliverResult:
        """Queue one recorded delivery again, same payload and same event ``id``.

        A disabled webhook or an open circuit drops it silently: call ``reset_circuit`` first.
        """
        route = path("/webhooks/{}/event_callbacks/{}/redeliver", id, callback_id)
        return cast(RedeliverResult, self._http.post(route, {}))
