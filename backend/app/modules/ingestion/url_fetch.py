"""SSRF-guarded URL fetching for web-clip ingestion."""

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

MAX_REDIRECTS = 5
MAX_BYTES = 10 * 1024 * 1024
TIMEOUT_SECONDS = 20.0


class UrlFetchError(Exception):
    pass


def validate_public_http_url(url: str) -> None:
    """Raise UrlFetchError unless url is http(s) resolving only to public addresses."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UrlFetchError("Only http and https URLs are supported.")
    if not parsed.hostname:
        raise UrlFetchError("URL has no host.")
    default_port = 443 if parsed.scheme == "https" else 80
    try:
        infos = socket.getaddrinfo(
            parsed.hostname, parsed.port or default_port, proto=socket.IPPROTO_TCP
        )
    except socket.gaierror as exc:
        raise UrlFetchError(f"Could not resolve host '{parsed.hostname}'.") from exc
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_multicast
            or address.is_reserved
            or address.is_unspecified
        ):
            raise UrlFetchError("URL resolves to a non-public address and was blocked.")


def fetch_url(url: str) -> tuple[bytes, str]:
    """Fetch with per-hop SSRF validation. Returns (body, final_url).

    The body is streamed and aborted at MAX_BYTES — never buffered whole first —
    so a hostile or huge URL cannot exhaust worker memory.
    """
    current = url
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            validate_public_http_url(current)
            with client.stream(
                "GET", current, headers={"User-Agent": "CortexBot/0.1 (+second-brain ingestion)"}
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise UrlFetchError("Redirect without a Location header.")
                    current = urljoin(current, location)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "html" not in content_type and "text" not in content_type:
                    raise UrlFetchError(
                        f"Unsupported content type '{content_type}' for URL ingestion."
                    )
                declared = response.headers.get("content-length")
                if declared and declared.isdigit() and int(declared) > MAX_BYTES:
                    raise UrlFetchError("Page exceeds the 10MB ingestion limit.")
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=64 * 1024):
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise UrlFetchError("Page exceeds the 10MB ingestion limit.")
                return bytes(body), current
    raise UrlFetchError("Too many redirects.")
