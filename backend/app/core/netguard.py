"""Outgoing-request guard (SSRF): the server only fetches public internet addresses.

Staff can type URLs (brand stores, logo links, order webhooks) that the server then
requests. Without this guard such a URL could point at the server itself (127.0.0.1),
the local network, or a cloud metadata service (169.254.169.254). Every request, and
every redirect hop, is checked after DNS resolution.
"""

from __future__ import annotations

import ipaddress
import socket
from functools import lru_cache
from urllib.parse import urlsplit

from app.core.config import get_settings


class BlockedAddress(Exception):
    """The URL points at a private, loopback or otherwise non-public address."""


def _is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


@lru_cache(maxsize=1024)
def _resolve(host: str) -> tuple[str, ...]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise BlockedAddress(f"Can't resolve {host}") from exc
    return tuple(sorted({info[4][0] for info in infos}))


def check_url(url: str) -> None:
    """Raise BlockedAddress unless the URL is http(s) to a public address."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise BlockedAddress("Only http(s) web addresses can be fetched.")
    if get_settings().allow_private_fetch:
        return
    host = parts.hostname
    try:
        ips: tuple[str, ...] = (str(ipaddress.ip_address(host)),)
    except ValueError:
        ips = _resolve(host)
    if not ips or not all(_is_public_ip(ip) for ip in ips):
        raise BlockedAddress(f"{host} is not a public internet address.")
