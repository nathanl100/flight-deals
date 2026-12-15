"""Tiny HTTP + disk-cache helpers (stdlib only)."""
import hashlib
import http.client
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from ..config import ROOT

CACHE_DIR = ROOT / ".cache"


def _ssl_context():
    cafile = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    return ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()


class ApiError(RuntimeError):
    pass


class RateLimited(ApiError):
    """The plan's hourly or monthly search limit is reached; the search was not made."""


class RateLimiter:
    """Keeps paid searches under a plan's hourly limit, remembered across runs.

    Every real (non-cached) request is logged with a timestamp in .cache/. When the
    last hour already holds `per_hour` requests, it either waits for the oldest to
    age out (wait=True) or refuses, so the run can finish and be resumed later.
    """

    def __init__(self, name, per_hour, wait=False, monthly_left=None, log=print):
        self.name, self.per_hour, self.wait, self.monthly_left, self.log = name, per_hour, wait, monthly_left, log
        self.path = CACHE_DIR / f"rate_{name}.json"
        self.stamps = json.loads(self.path.read_text()) if self.path.exists() else []
        self.refused = 0
        self.resume_at = None

    def _prune(self):
        cutoff = time.time() - 3600
        self.stamps = [t for t in self.stamps if t > cutoff]

    def used_this_hour(self):
        self._prune()
        return len(self.stamps)

    def seed(self, used_this_hour):
        """Account for searches made elsewhere (from the provider's own counter)."""
        self._prune()
        missing = used_this_hour - len(self.stamps)
        if missing > 0:
            self.stamps += [time.time()] * missing

    def acquire(self):
        if self.monthly_left is not None and self.monthly_left <= 0:
            self.refused += 1
            return False
        self._prune()
        if len(self.stamps) >= self.per_hour:
            free_at = min(self.stamps) + 3601
            if not self.wait:
                self.refused += 1
                self.resume_at = free_at
                return False
            delay = free_at - time.time()
            self.log(f"  {self.name}: hourly limit of {self.per_hour} reached, waiting {delay / 60:.0f} min...")
            time.sleep(max(0, delay))
            self._prune()
        self.stamps.append(time.time())
        if self.monthly_left is not None:
            self.monthly_left -= 1
        CACHE_DIR.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.stamps))
        return True


def get_json(url, params, headers=None, cache_hours=0, secret_params=("api_key",), limiter=None):
    """GET a JSON endpoint, caching the response on disk. Secrets are kept out of the cache key."""
    public = {k: v for k, v in params.items() if k not in secret_params}
    key = hashlib.sha256((url + json.dumps(public, sort_keys=True)).encode()).hexdigest()[:32]
    path = CACHE_DIR / f"{key}.json"
    if cache_hours and path.exists() and time.time() - path.stat().st_mtime < cache_hours * 3600:
        return json.loads(path.read_text()), True

    if limiter and not limiter.acquire():
        raise RateLimited(f"{limiter.name} search limit reached")

    full = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(full, headers={"Accept": "application/json", **(headers or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
                data = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            if e.code == 429 and limiter:
                # The service says we're over its limit: stop asking this run.
                limiter.stamps += [time.time()] * max(0, limiter.per_hour - len(limiter.stamps))
                limiter.refused += 1
                limiter.resume_at = time.time() + 3600
                raise RateLimited(f"{limiter.name} returned HTTP 429 (rate limit)")
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(2 ** attempt * 2)
                continue
            raise ApiError(f"{url} -> HTTP {e.code}: {body}") from None
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise ApiError(f"{url} -> {e.reason}") from None
        except (OSError, http.client.HTTPException) as e:
            # Connection reset / dropped mid-response (common through proxies): retry.
            if attempt < 2:
                time.sleep(2 ** attempt * 2)
                continue
            raise ApiError(f"{url} -> {type(e).__name__}: {e}") from None

    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps(data))
    return data, False
