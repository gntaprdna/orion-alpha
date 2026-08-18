"""
Route all Yahoo Finance HTTP traffic through a Cloudflare Worker proxy so a
CDN/IP-blocked VPS can still reach Yahoo. No-op unless YF_PROXY_BASE is set.

Set in env:
  YF_PROXY_BASE=https://<your-worker>.workers.dev
  YF_PROXY_SECRET=<optional shared secret matching the Worker>

Rewrites e.g.  https://query2.finance.yahoo.com/v8/finance/chart/BBCA.JK?...
        ->     https://<worker>/query2.finance.yahoo.com/v8/finance/chart/BBCA.JK?...
patched at the curl_cffi + requests Session layer, so it catches yfinance's
constants AND its inline-hardcoded hosts AND the cookie/crumb flow.
"""
import os
from urllib.parse import urlsplit

def _resolve():
    base = (os.environ.get("YF_PROXY_BASE") or "").strip()
    secret = (os.environ.get("YF_PROXY_SECRET") or "").strip()
    if base:
        return base.rstrip("/"), secret
    # Fallback: read .env directly so the patch works regardless of dotenv/import order.
    import pathlib
    here = pathlib.Path(__file__).resolve()
    for envf in [pathlib.Path.cwd() / ".env", here.parent.parent / ".env", here.parent / ".env"]:
        try:
            if not envf.is_file():
                continue
            for line in envf.read_text().splitlines():
                s = line.strip()
                if s.startswith("YF_PROXY_BASE="):
                    base = s.split("=", 1)[1].strip().strip('"').strip("'")
                elif s.startswith("YF_PROXY_SECRET="):
                    secret = s.split("=", 1)[1].strip().strip('"').strip("'")
            if base:
                break
        except Exception:
            pass
    return base.rstrip("/"), secret


_WORKER, _SECRET = _resolve()


def _rewrite(url):
    if not _WORKER or "yahoo.com" not in str(url):
        return url, None
    try:
        parts = urlsplit(url)
    except Exception:
        return url, None
    host = parts.netloc
    if not host.endswith("yahoo.com"):
        return url, None
    new = f"{_WORKER}/{host}{parts.path}"
    if parts.query:
        new += "?" + parts.query
    return new, host


def _inject_secret(kw):
    if not _SECRET:
        return kw
    h = dict(kw.get("headers") or {})
    h["X-Proxy-Secret"] = _SECRET
    kw["headers"] = h
    return kw


def install():
    if not _WORKER:
        return False
    patched = []
    # curl_cffi (yfinance's default transport)
    try:
        from curl_cffi.requests import Session as _CS
        if not getattr(_CS, "_yf_proxy_patched", False):
            _orig = _CS.request
            def _req(self, method, url, *a, **kw):
                nu, host = _rewrite(url)
                if host:
                    url = nu
                    kw = _inject_secret(kw)
                return _orig(self, method, url, *a, **kw)
            _CS.request = _req
            _CS._yf_proxy_patched = True
            patched.append("curl_cffi")
    except Exception:
        pass
    # plain requests (fallback)
    try:
        import requests as _rq
        if not getattr(_rq.Session, "_yf_proxy_patched", False):
            _orig2 = _rq.Session.request
            def _req2(self, method, url, *a, **kw):
                nu, host = _rewrite(url)
                if host:
                    url = nu
                    kw = _inject_secret(kw)
                return _orig2(self, method, url, *a, **kw)
            _rq.Session.request = _req2
            _rq.Session._yf_proxy_patched = True
            patched.append("requests")
    except Exception:
        pass
    return patched


_INSTALLED = install()
