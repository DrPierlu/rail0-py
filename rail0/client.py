from __future__ import annotations

from collections.abc import Mapping
from types import TracebackType

from .core.http import HttpClient, Logger
from .resources.accounts import AccountsResource
from .resources.analytics import AnalyticsResource
from .resources.auth import AuthResource
from .resources.chains import ChainsResource
from .resources.disputes import DisputesResource
from .resources.events import EventsResource
from .resources.health import HealthResource
from .resources.payment_methods import PaymentMethodsResource
from .resources.payments import PaymentsResource
from .resources.payout_destinations import PayoutDestinationsResource
from .resources.payouts import PayoutsResource
from .resources.tokens import TokensResource
from .resources.wallets import WalletsResource
from .resources.webhooks import WebhooksResource


class Rail0Client:
    """Entry point of the SDK.

        client = Rail0Client("https://api.rail0.xyz")
        client.auth.login(PRIVATE_KEY, "api.rail0.xyz")
        client.payments.list(status="authorized")

    It keeps its connections open: ``close()`` it, or use it in a ``with``. One client carries
    one session, so use a client per signed-in wallet.
    """

    def __init__(
        self,
        base_url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float = 30.0,
        logger: Logger | None = None,
        max_retries: int = 0,
        retry_delay: float = 0.2,
        retry_on_429: bool = False,
        retry_after_cap: float = 60.0,
    ) -> None:
        """
        Args:
            base_url: the gateway's URL, e.g. ``"https://api.rail0.xyz"``.
            headers: sent with every request.
            timeout: seconds before an attempt fails, the reading of the body included.
            logger: called once per attempt. ``debug_logger`` prints them.
            max_retries: extra attempts after a network error or a timeout. READS ONLY: a write
                may have been carried out even when no answer came back.
            retry_delay: seconds before the first retry. It doubles each time.
            retry_on_429: wait and repeat a rate-limited request, whatever its method: the
                gateway refused it before running anything. Off by default, because the wait
                blocks the caller: read ``Rail0ApiError.retry_after`` instead.
            retry_after_cap: the longest ``Retry-After`` to honor, in seconds.
        """
        self._http = HttpClient(
            base_url,
            headers=headers,
            timeout=timeout,
            logger=logger,
            max_retries=max_retries,
            retry_delay=retry_delay,
            retry_on_429=retry_on_429,
            retry_after_cap=retry_after_cap,
        )
        self.auth = AuthResource(self._http)
        self.chains = ChainsResource(self._http)
        self.tokens = TokensResource(self._http)
        self.payments = PaymentsResource(self._http)
        self.disputes = DisputesResource(self._http)
        self.accounts = AccountsResource(self._http)
        self.wallets = WalletsResource(self._http)
        self.payment_methods = PaymentMethodsResource(self._http)
        self.webhooks = WebhooksResource(self._http)
        self.events = EventsResource(self._http)
        self.payout_destinations = PayoutDestinationsResource(self._http)
        self.payouts = PayoutsResource(self._http)
        self.analytics = AnalyticsResource(self._http)
        self.health = HealthResource(self._http)

    def set_auth_token(self, token: str | None) -> None:
        """Use this token from now on, or none. ``auth.login`` does it for you."""
        self._http.set_auth_token(token)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Rail0Client:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
