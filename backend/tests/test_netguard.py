"""The server never fetches private, loopback or metadata addresses (SSRF guard)."""

import httpx
import pytest

from app.collectors.http import PoliteClient, PrivateAddress
from app.core import netguard
from app.core.netguard import BlockedAddress, check_url


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api/v1/admin/users",
        "http://localhost/",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "ftp://example.com/file",
        "file:///etc/passwd",
    ],
)
def test_internal_and_non_web_urls_are_refused(url) -> None:
    with pytest.raises(BlockedAddress):
        check_url(url)


def test_public_addresses_pass(monkeypatch) -> None:
    monkeypatch.setattr(netguard, "_resolve", lambda host: ("93.184.216.34",))
    check_url("https://shop.example/products.json")
    check_url("https://8.8.8.8/")


def test_a_name_that_resolves_to_a_private_address_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(netguard, "_resolve", lambda host: ("93.184.216.34", "10.1.2.3"))
    with pytest.raises(BlockedAddress):
        check_url("https://sneaky.example/")


def test_polite_client_refuses_before_sending() -> None:
    client = PoliteClient(min_interval_seconds=0)  # real transport -> guard active
    try:
        with pytest.raises(PrivateAddress):
            client._client.get("http://127.0.0.1:9/robots.txt")
    finally:
        client.close()


def test_redirect_to_an_internal_address_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(
        netguard,
        "_resolve",
        lambda host: ("93.184.216.34",) if host == "shop.example" else ("127.0.0.1",),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://internal.example/secret"})

    # Same hook as production, on a mock transport.
    from app.collectors.http import _guard

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=True,
        event_hooks={"request": [_guard]},
    )
    with client, pytest.raises(PrivateAddress):
        client.get("https://shop.example/start")
