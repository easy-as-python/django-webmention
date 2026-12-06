import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests

try:
    from django.core.urlresolvers import Resolver404, resolve
except ImportError:
    from django.urls import Resolver404, resolve


def url_resolves(url):
    try:
        resolve(urlparse(url).path)
    except Resolver404:
        return False
    return True


MAX_REDIRECTS = 5
FETCH_TIMEOUT = 10


def _is_public_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except (socket.gaierror, UnicodeError, ValueError):
        return False
    for info in infos:
        address = ipaddress.ip_address(info[4][0].split("%")[0])
        if getattr(address, "ipv4_mapped", None):
            address = address.ipv4_mapped
        if not address.is_global:
            return False
    return True


def fetch_and_validate_source(source, target):
    url = source
    for _ in range(MAX_REDIRECTS + 1):
        if not _is_public_url(url):
            raise SourceFetchError("Source URL is not allowed")
        response = requests.get(url, timeout=FETCH_TIMEOUT, allow_redirects=False)
        if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("Location"):
            url = urljoin(url, response.headers["Location"])
            continue
        break
    else:
        raise SourceFetchError("Too many redirects")
    if response.status_code == 200:
        if target in response.text:
            return response.text
        else:
            raise TargetNotFoundError("Source URL did not contain target URL")
    else:
        raise SourceFetchError("Could not fetch source URL")


class SourceFetchError(Exception):
    pass


class TargetNotFoundError(Exception):
    pass
