"""Rate-limited HTTP with a disk cache. Platform-agnostic.

Each response is stored as JSON under data/raw/<key>.json. That cache *is* the
raw data layer: tables are rebuilt from it on every run.

- Live data is re-fetched after a TTL.
- Data requested with ``final=True`` (completed weeks) is fetched fresh once
  and then served from disk forever. Keys fetched in their final state are
  recorded in data/raw/_final_manifest.json, so a week cached *before* it
  became final (stat corrections still possible) is re-fetched exactly once.
- An optional ``transform`` trims a response before it is cached (ESPN player
  payloads are ~10 KB each, mostly rankings and outlook text).
- Request headers and cookies are never part of the cache key or the cached
  file, so credentials are never written to disk.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable

import requests

import config


class HttpError(RuntimeError):
    def __init__(self, msg: str, status: int | None = None):
        super().__init__(msg)
        self.status = status


class RateLimiter:
    """Minimum spacing between requests (simple and deterministic)."""

    def __init__(self, per_minute: int):
        self.interval = 60.0 / per_minute
        self._last = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            delay = self._last + self.interval - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


class CachedHttp:
    def __init__(self, cache_dir: Path, per_minute: int, force_refresh: bool = False):
        self.cache_dir = Path(cache_dir)
        self.session = requests.Session()
        self.session.headers["User-Agent"] = config.USER_AGENT
        self.limiter = RateLimiter(per_minute)
        self.force_refresh = force_refresh
        self.stats = {"network": 0, "cache": 0, "bytes": 0}
        self._manifest: dict | None = None

    # --- manifest of keys fetched in their final state ---
    @property
    def _manifest_path(self) -> Path:
        return self.cache_dir / "_final_manifest.json"

    def _load_manifest(self) -> dict:
        if self._manifest is None:
            p = self._manifest_path
            self._manifest = json.loads(p.read_text()) if p.exists() else {}
        return self._manifest

    def _mark_final(self, key: str) -> None:
        # Re-read before writing so concurrent adapters sharing the cache don't clobber each other.
        p = self._manifest_path
        on_disk = json.loads(p.read_text()) if p.exists() else {}
        on_disk.update(self._load_manifest())
        on_disk[key] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._manifest = on_disk
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(on_disk, indent=0, sort_keys=True))
        tmp.replace(p)

    def _path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get_json(self, url: str, key: str, *, ttl: float | None = None, final: bool = False,
                 params: Any = None, headers: dict | None = None, cookies: dict | None = None,
                 transform: Callable[[Any], Any] | None = None) -> Any:
        p = self._path(key)
        if p.exists():
            if final and key in self._load_manifest():
                self.stats["cache"] += 1
                return json.loads(p.read_text())
            fresh = ttl is not None and (time.time() - p.stat().st_mtime) < ttl
            if not final and fresh and not self.force_refresh:
                self.stats["cache"] += 1
                return json.loads(p.read_text())
        data = self._fetch(url, params, headers, cookies)
        if transform is not None:
            data = transform(data)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(p)  # atomic: never leave a half-written cache file
        if final:
            self._mark_final(key)
        return data

    def _fetch(self, url: str, params=None, headers=None, cookies=None) -> Any:
        last: Exception | None = None
        for attempt in range(config.HTTP_RETRIES):
            self.limiter.wait()
            try:
                r = self.session.get(url, params=params, headers=headers, cookies=cookies,
                                     timeout=config.HTTP_TIMEOUT_S)
                self.stats["network"] += 1
                self.stats["bytes"] += len(r.content)
            except requests.RequestException as e:
                last = e
                time.sleep(2 ** attempt)
                continue
            if r.status_code in (401, 403, 404):
                # Not transient: don't retry. Callers turn these into clear messages.
                raise HttpError(f"HTTP {r.status_code} for {url}", r.status_code)
            if r.status_code == 429 or r.status_code >= 500:
                last = HttpError(f"HTTP {r.status_code} for {url}", r.status_code)
                time.sleep(2 ** attempt)
                continue
            try:
                r.raise_for_status()
                return r.json()
            except (requests.HTTPError, ValueError) as e:
                raise HttpError(f"Bad response from {url}: {e}", r.status_code) from e
        raise HttpError(f"GET {url} failed after {config.HTTP_RETRIES} tries: {last}")
