"""Cached HTTP downloads. Files land in data/raw/<sport>/ and are never re-fetched unless forced."""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "sports-model-research/0.1"


def fetch(url: str, dest: Path, force: bool = False, retries: int = 4) -> Path | None:
    """Download url to dest. Returns dest, or None on a 404 (file not published)."""
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
            return dest
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
        time.sleep(2 ** attempt)
    raise RuntimeError(f"Download failed after {retries} attempts: {url} ({err})")
