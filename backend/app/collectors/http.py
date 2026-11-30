"""Polite HTTP client shared by every collector.

- Identifies itself with a descriptive User-Agent (never impersonates a browser).
- Honors robots.txt per host.
- Rate-limits per host.
- Retries only transient failures, with exponential backoff and a hard attempt cap.
- Never attempts to bypass authentication, CAPTCHAs or anti-bot protection (spec §9):
  401/403/429-with-challenge responses surface as errors for a human to review.
"""

from __future__ import annotations

import time
import urllib.robotparser
from urllib.parse import urlsplit

import httpx

from app.core.config import get_settings
from app.core.netguard import BlockedAddress, check_url

TRANSIENT_STATUS = {500, 502, 503, 504}
MAX_ATTEMPTS = 4


class SourceBlocked(Exception):
    """The source refused access (robots.txt, 401/403). Do not retry automatically."""


class PrivateAddress(SourceBlocked):
    """The URL (or a redirect) points at a non-public address; never fetched (SSRF guard)."""


def _guard(request: httpx.Request) -> None:
    try:
        check_url(str(request.url))
    except BlockedAddress as exc:
        raise PrivateAddress(str(exc)) from exc


class PoliteClient:
    def __init__(
        self,
        min_interval_seconds: float = 2.0,
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
    ) -> None:
        self.user_agent = get_settings().collector_user_agent
        self.min_interval = min_interval_seconds
        self._sleep = sleep
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": self.user_agent},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
            # Every request and redirect hop must go to a public address. Tests inject a
            # fake transport with made-up hosts, so the check applies to real traffic only.
            event_hooks={"request": [] if transport is not None else [_guard]},
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # --- robots & pacing ---

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(origin)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:
                resp = self._client.get(f"{origin}/robots.txt")
                if resp.status_code >= 400:
                    rp.parse([])  # no robots.txt → allowed
                else:
                    rp.parse(resp.text.splitlines())
            except httpx.HTTPError:
                rp.parse([])
            self._robots[origin] = rp
            delay = rp.crawl_delay(self.user_agent)
            if delay:
                self.min_interval = max(self.min_interval, float(delay))
        return rp.can_fetch(self.user_agent, url)

    def sitemaps(self, url: str) -> list[str]:
        """Sitemap URLs declared in the site's robots.txt ("Sitemap:" lines)."""
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        self.allowed(origin + "/")  # loads and caches robots.txt
        return list(self._robots[origin].site_maps() or [])

    def pace(self, url: str) -> None:
        """Wait out the per-host interval (for fetches made by something other than get())."""
        self._pace(urlsplit(url).netloc)

    def _pace(self, host: str) -> None:
        last = self._last_hit.get(host)
        if last is not None:
            wait = self.min_interval - (time.monotonic() - last)
            if wait > 0:
                self._sleep(wait)
        self._last_hit[host] = time.monotonic()

    # --- requests ---

    def get(self, url: str, **kwargs) -> httpx.Response:
        if not self.allowed(url):
            raise SourceBlocked(f"robots.txt disallows {url}")
        host = urlsplit(url).netloc
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._pace(host)
            try:
                resp = self._client.get(url, **kwargs)
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError):
                if attempt == MAX_ATTEMPTS:
                    raise
            else:
                if resp.status_code in (401, 403):
                    raise SourceBlocked(f"{resp.status_code} from {url}")
                if resp.status_code == 429 or resp.status_code in TRANSIENT_STATUS:
                    if attempt == MAX_ATTEMPTS:
                        resp.raise_for_status()
                    retry_after = resp.headers.get("retry-after", "")
                    if retry_after.isdigit():
                        self._sleep(min(int(retry_after), 300))
                        continue
                else:
                    resp.raise_for_status()
                    return resp
            self._sleep(min(2**attempt, 60))  # 2, 4, 8 … capped
        raise RuntimeError("unreachable")
