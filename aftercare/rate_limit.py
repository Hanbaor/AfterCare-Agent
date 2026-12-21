"""Shared sliding-window IP rate limiting with reverse-proxy-safe client IP extraction."""

import os
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

_LOCK = threading.Lock()
_BUCKETS: dict[tuple[str, str], deque[float]] = {}
_LOCAL_HOSTS = {"127.0.0.1", "::1", "testclient"}


def client_ip(request: Request) -> str:
    """Resolve client IP safely behind Caddy or Cloudflare.

    - If TRUST_CF_HEADER=1 (Cloudflare orange-cloud active), prefer CF-Connecting-IP.
    - Behind local Caddy (127.0.0.1/::1), prefer the rightmost X-Forwarded-For hop appended
      by Caddy (immune to spoofed CF-Connecting-IP or leading XFF headers).
    - Fall back to CF-Connecting-IP only when X-Forwarded-For is absent.
    """
    peer = request.client.host if request.client else ""
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip()
    if os.getenv("TRUST_CF_HEADER") == "1" and cf_ip:
        return cf_ip[:64]
    if peer in _LOCAL_HOSTS or not peer:
        xff = (request.headers.get("x-forwarded-for") or "").strip()
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                return parts[-1][:64]
        if cf_ip:
            return cf_ip[:64]
    return (peer or "unknown")[:64]


def is_direct_local(request: Request) -> bool:
    """True only for direct loopback test/CI calls that did not traverse an external reverse proxy."""
    peer = request.client.host if request.client else ""
    return peer in _LOCAL_HOSTS and not request.headers.get("x-forwarded-for")


def enforce_rate_limit(
    request: Request,
    bucket: str,
    limit: int,
    *,
    window_seconds: float = 60.0,
    detail: str = "请求过于频繁，请稍后再试",
    exempt_direct_local: bool = False,
) -> None:
    if exempt_direct_local and is_direct_local(request):
        return
    ip = client_ip(request)
    now = time.monotonic()
    cutoff = now - window_seconds
    key = (bucket, ip)
    with _LOCK:
        if len(_BUCKETS) > 4096:
            stale = [k for k, q in _BUCKETS.items() if not q or q[-1] <= cutoff]
            for k in stale:
                _BUCKETS.pop(k, None)
        q = _BUCKETS.setdefault(key, deque())
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, detail)
        q.append(now)


def reset_rate_limits(bucket_prefix: str = "") -> None:
    with _LOCK:
        if not bucket_prefix:
            _BUCKETS.clear()
        else:
            for k in [k for k in _BUCKETS if k[0].startswith(bucket_prefix)]:
                _BUCKETS.pop(k, None)
