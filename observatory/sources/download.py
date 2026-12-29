"""
Downloading, for every source.

- One honest, generic User-Agent. No cookies, no browser impersonation.
- A pause between requests to the same server.
- A 401, 403 or 429 raises Blocked. Loaders stop; they do not retry.
- An interrupted file continues from its .part when the server's ETag or
  Last-Modified still matches.
"""

import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

import certifi

USER_AGENT = "observatory-bot/1.0 (personal non-commercial research)"
PAUSE = 2.0             # seconds between requests to one server
# Wikimedia allows 10 requests a minute to clients it cannot identify, and ours
# sends no contact address. GitHub's file server is made for many small requests.
PAUSES = {"en.wikipedia.org": 6.5, "raw.githubusercontent.com": 0.4}
TIMEOUT = 120
CHUNK = 1 << 16

# Python on a Mac trusts no server until a separate step of its installer is run, so the
# certificates that came with the packages are accepted beside the system's own.
TRUST = ssl.create_default_context()
TRUST.load_verify_locations(certifi.where())

_next_turn = {}
_turn = threading.Lock()


class Blocked(RuntimeError):
    """The server refused us (401/403/429). Do not retry or work around it."""


def open_url(request, timeout=TIMEOUT):
    return urllib.request.urlopen(request, timeout=timeout, context=TRUST)


def wait_turn(url):
    """Sleep until this server may be asked again."""
    host = urlsplit(url).netloc
    with _turn:
        now = time.monotonic()
        start = max(now, _next_turn.get(host, 0))
        _next_turn[host] = start + PAUSES.get(host, PAUSE)
    time.sleep(start - now)


def refused(error, url):
    """The Blocked to raise for an HTTP error that is a refusal, or None."""
    if error.code in (401, 403, 429):
        return Blocked(f"HTTP {error.code} from {urlsplit(url).netloc}; not retrying.")
    return None


def download(url, path, opener=open_url):
    """Download url to path, which appears only once it is complete. Returns the path."""
    part, tag_file = path + ".part", path + ".part.tag"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    have, tag = 0, ""
    if os.path.exists(part) and os.path.exists(tag_file):
        have = os.path.getsize(part)
        with open(tag_file, encoding="utf-8") as f:
            tag = f.read()
    if have and tag:
        headers |= {"Range": f"bytes={have}-", "If-Range": tag}

    wait_turn(url)
    try:
        response = opener(urllib.request.Request(url, headers=headers), timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        if blocked := refused(e, url):
            raise blocked from e
        if e.code == 416 and have:   # the .part no longer fits the file: start over
            os.remove(part)
            return download(url, path, opener)
        raise

    with response:
        validator = response.headers.get("ETag") or ""
        if not validator or validator.startswith("W/"):
            validator = response.headers.get("Last-Modified") or ""
        with open(tag_file, "w", encoding="utf-8") as f:
            f.write(validator)
        received = 0
        with open(part, "ab" if response.status == 206 else "wb") as f:
            while chunk := response.read(CHUNK):
                f.write(chunk)
                received += len(chunk)
        expected = response.headers.get("Content-Length")
    if expected is not None and received != int(expected):
        raise OSError(f"{os.path.basename(path)}: got {received} of {expected} bytes; run again to resume.")

    os.replace(part, path)
    os.remove(tag_file)
    print(f"  got {os.path.basename(path)} ({os.path.getsize(path):,} bytes)")
    return path
