"""Bounded network I/O. Provider errors never include URLs, keys, or response bodies."""
import http.client
import ipaddress
import json
import socket
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Transport:
    def __init__(self, timeout=20):
        self.timeout = timeout

    def request(self, url, *, payload=None, headers=None, max_bytes=10000000, retries=2):
        if urlparse(url).scheme not in {"http", "https"}:
            raise ValueError("Only http(s) endpoints are supported")
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(url, data=body, headers={"User-Agent": "FailureSensorIQ-LiteratureAgent/0.2", **({"Content-Type": "application/json"} if body else {}), **(headers or {})})
        # Do not retry potentially billable model POST requests automatically.
        attempts = retries + 1 if payload is None else 1
        for attempt in range(attempts):
            try:
                with build_opener(NoRedirect()).open(req, timeout=self.timeout) as response:
                    data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise RuntimeError("Provider response exceeds size limit")
                return data
            except HTTPError as exc:
                status = exc.code
                exc.close()
                if status in {429, 500, 502, 503, 504} and attempt + 1 < attempts:
                    time.sleep(min(2 ** attempt, 3))
                    continue
                raise RuntimeError(f"Provider returned HTTP {status}") from None
            except (URLError, TimeoutError, OSError):
                raise RuntimeError("Provider connection failed or timed out") from None

    def json(self, url, **kwargs):
        try:
            return json.loads(self.request(url, **kwargs))
        except (ValueError, UnicodeError):
            raise RuntimeError("Provider returned invalid JSON") from None


def public_addresses(host, port):
    addresses = sorted({row[4][0] for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError("Full-text URL must resolve exclusively to public addresses")
    return addresses


def fetch_public_pdf(url, *, timeout=20, max_bytes=15000000):
    """Pin the connection to a checked public IP; revalidate every redirect.

    Model/API endpoints use Transport and may intentionally be localhost.
    Arbitrary full-text hosts use this separate SSRF-resistant downloader.
    """
    for _ in range(5):
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
            raise ValueError("Full text requires an HTTPS URL on port 443 without credentials")
        addresses = public_addresses(parsed.hostname, 443)
        connection = http.client.HTTPSConnection(parsed.hostname, timeout=timeout)
        try:
            sock = socket.create_connection((addresses[0], 443), timeout=timeout)
            try:
                connection.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=parsed.hostname)
            except Exception:
                sock.close()
                raise
            target = parsed.path or "/"
            if parsed.query:
                target += "?" + parsed.query
            connection.request("GET", target, headers={"User-Agent": "FailureSensorIQ-LiteratureAgent/0.2", "Accept": "application/pdf"})
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise RuntimeError("Full-text redirect lacks destination")
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise RuntimeError(f"Full-text server returned HTTP {response.status}")
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise RuntimeError("PDF exceeds configured size limit")
            if not data.lstrip().startswith(b"%PDF-"):
                raise ValueError("Response is not a PDF; no paywall or HTML page treated as evidence")
            return data, url
        except (OSError, http.client.HTTPException):
            raise RuntimeError("Full-text connection failed") from None
        finally:
            connection.close()
    raise RuntimeError("Too many full-text redirects")
