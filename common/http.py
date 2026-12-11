"""Polite HTTP helpers: one User-Agent, retries that honour Retry-After."""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "art-movement-recognition/0.2 (research rebuild of a 2015 student project; python urllib)"}


def fetch(url: str, params: dict | None = None, tries: int = 6, timeout: int = 90) -> bytes:
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    err: Exception | None = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            err = e
            wait = int(e.headers.get("Retry-After") or 0) or 5 * (i + 1)
            print(f"  HTTP {e.code}, retry in {min(wait, 120)} s: {url[:90]}", file=sys.stderr, flush=True)
            time.sleep(min(wait, 120))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
            print(f"  {type(e).__name__}, retry in {5 * (i + 1)} s: {url[:90]}", file=sys.stderr, flush=True)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"giving up on {url[:120]}: {err}")


def get_json(url: str, params: dict | None = None, **kw):
    return json.loads(fetch(url, params, **kw))
