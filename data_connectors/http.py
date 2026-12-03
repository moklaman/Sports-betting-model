"""Cached JSON GET with TTL. Every response is stored with its fetch timestamp (UTC), which is the
`snapshot_utc` used by the leakage/cutoff checks downstream.

Cache: data/cache/<namespace>/<sha1(url)>.json  ->  {"fetched_utc": ..., "url": ..., "data": ...}
Historical/final data can use ttl=None (cache forever); live data (odds, injuries) uses short TTLs.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from shared.paths import DATA, ensure

CACHE = DATA / "cache"
UA = "Mozilla/5.0 (sports-model-research)"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cache_path(namespace: str, url: str):
    return ensure(CACHE / namespace) / (hashlib.sha1(url.encode()).hexdigest() + ".json")


def get_json(url: str, params: dict | None = None, namespace: str = "misc", ttl: float | None = 3600,
             redact: tuple = (), timeout: int = 30, retries: int = 3, headers: dict | None = None):
    """Returns (data, meta). meta = {fetched_utc, from_cache, headers}.
    `redact` names query params (e.g. apiKey) excluded from the cache key and stored URL."""
    params = params or {}
    full = url + ("?" + urllib.parse.urlencode(params) if params else "")
    key_params = {k: v for k, v in params.items() if k not in redact}
    key_url = url + ("?" + urllib.parse.urlencode(key_params) if key_params else "")
    cp = _cache_path(namespace, key_url)
    if cp.exists():
        blob = json.loads(cp.read_text())
        age = time.time() - datetime.strptime(blob["fetched_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc).timestamp()
        if ttl is None or age < ttl:
            return blob["data"], {"fetched_utc": blob["fetched_utc"], "from_cache": True, "headers": blob.get("headers", {})}

    err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(full, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode())
                hdrs = {k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-requests")}
            fetched = now_utc()
            cp.write_text(json.dumps({"fetched_utc": fetched, "url": key_url, "headers": hdrs, "data": data}))
            return data, {"fetched_utc": fetched, "from_cache": False, "headers": hdrs}
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            if e.code in (400, 401, 403, 404, 422):
                raise RuntimeError(f"HTTP {e.code} for {key_url}: {body}") from None
            err = f"HTTP {e.code}: {body}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = str(e)
        time.sleep(1.5 * 2 ** attempt)
    raise RuntimeError(f"GET failed after {retries} tries: {key_url} ({err})")
