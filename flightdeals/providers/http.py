"""Tiny HTTP + disk-cache helpers (stdlib only)."""
import hashlib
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


def get_json(url, params, headers=None, cache_hours=0, secret_params=("api_key",)):
    """GET a JSON endpoint, caching the response on disk. Secrets are kept out of the cache key."""
    public = {k: v for k, v in params.items() if k not in secret_params}
    key = hashlib.sha256((url + json.dumps(public, sort_keys=True)).encode()).hexdigest()[:32]
    path = CACHE_DIR / f"{key}.json"
    if cache_hours and path.exists() and time.time() - path.stat().st_mtime < cache_hours * 3600:
        return json.loads(path.read_text()), True

    full = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(full, headers={"Accept": "application/json", **(headers or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as r:
                data = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(2 ** attempt * 2)
                continue
            raise ApiError(f"{url} -> HTTP {e.code}: {body}") from None
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise ApiError(f"{url} -> {e.reason}") from None

    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps(data))
    return data, False
