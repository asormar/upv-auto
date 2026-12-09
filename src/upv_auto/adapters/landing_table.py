"""Activity table client that can reuse the page the CAS login landed on.

When the HTTP login starts at the activity-table URL (`first_try_url` in
`adapters.httpx_cas_auth`), a successful login may land back on that very
table. `LandingTableClient` wraps the real table client and, on the first
`fetch_groups` call only, serves that landing page instead of downloading
the table again — provided the landing really is this activity's table
(same `sic_depact.HSemActividades` route and same `p_codacti`) and parsing
it yields groups. Every other case (portal landing, CAS page, another
activity, a table without groups, no landing at all) and every later call
delegates to the wrapped client, so the login page can never silently
replace a download the caller expected to happen. `follow_booking` always
delegates: a booking response is only meaningful fresh.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from urllib.parse import parse_qs, urlparse

from upv_auto.adapters.httpx_booking import RESPONSE_ENCODING
from upv_auto.adapters.upv_activities_parser import parse_groups
from upv_auto.adapters.upv_urls import DEFAULT_BASE_URL, activity_table_url
from upv_auto.domain.models import Activity, GroupAvailability, Session, TableSnapshot
from upv_auto.ports import ActivityTableClient

logger = logging.getLogger(__name__)

_ACTIVITY_TABLE_ROUTE = "sic_depact.hsemactividades"

# What a landing source returns: the final URL and the raw page bytes of the
# login landing (see `LandingPage` in `adapters.httpx_cas_auth`, which is a
# plain `(url, content)` pair). Objects with `url`/`content` (or `body`)
# attributes are accepted too.
LandingSource = Callable[[], object]


def _landing_parts(landing: object) -> tuple[str, bytes | str] | None:
    """Normalise a landing source's return value to `(url, content)`."""
    if landing is None:
        return None
    if isinstance(landing, tuple) and len(landing) == 2:
        url, content = landing
    else:
        url = getattr(landing, "url", None)
        content = getattr(landing, "content", None)
        if content is None:
            content = getattr(landing, "body", None)
        if url is None or content is None:
            return None
    if not isinstance(content, (bytes, str, bytearray)):
        return None
    return str(url), bytes(content) if isinstance(content, bytearray) else content


class LandingTableClient:
    """`ActivityTableClient` decorator reusing a login landing page once.

    `landing_source` is called at most once, on the first `fetch_groups`;
    return the login's final page from it (e.g.
    `lambda: authenticator.last_landing`).
    """

    def __init__(
        self,
        inner: ActivityTableClient,
        landing_source: LandingSource,
        activity: Activity,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        self._inner = inner
        self._landing_source = landing_source
        self._activity = activity
        self._base_url = base_url
        self._landing_consumed = False

    def fetch_groups(self, session: Session) -> TableSnapshot:
        if self._landing_consumed:
            return self._inner.fetch_groups(session)
        # The landing page is a one-shot optimisation: whatever happens on
        # this first call, later calls always download through `inner`.
        self._landing_consumed = True
        try:
            snapshot = self._snapshot_from_landing()
        except Exception:  # a landing we cannot read must never break the refresh
            snapshot = None
        if snapshot is None:
            return self._inner.fetch_groups(session)
        return snapshot

    def follow_booking(self, session: Session, group: GroupAvailability) -> TableSnapshot:
        return self._inner.follow_booking(session, group)

    def _snapshot_from_landing(self) -> TableSnapshot | None:
        """The landing page as a table snapshot, or None if it is not usable."""
        parts = _landing_parts(self._landing_source())
        if parts is None:
            return None
        url, content = parts
        if not self._is_activity_table(url):
            return None
        html = content if isinstance(content, str) else content.decode(RESPONSE_ENCODING)
        groups = parse_groups(html)
        if not groups:
            return None
        logger.info("Login landing page reused as the activity table")
        return TableSnapshot(groups=groups)

    def _is_activity_table(self, url: str) -> bool:
        """True if `url` is this activity's table route with its `p_codacti`."""
        parsed = urlparse(url)
        expected_path = urlparse(activity_table_url(self._activity, base_url=self._base_url)).path
        path = parsed.path.rstrip("/").lower()
        if path != expected_path.lower() and not path.endswith(_ACTIVITY_TABLE_ROUTE):
            return False
        return parse_qs(parsed.query).get("p_codacti") == [self._activity.codacti]

    def close(self) -> None:
        close = getattr(self._inner, "close", None)
        if callable(close):
            close()

    def __enter__(self) -> "LandingTableClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
