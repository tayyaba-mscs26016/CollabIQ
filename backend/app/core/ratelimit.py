"""Simple in-memory sliding-window rate limiter (single local server)."""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException


class RateLimiter:
    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_s: int) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window_s:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(429, f"Too many requests - please wait {int(window_s - (now - q[0])) + 1}s")
            q.append(now)


limiter = RateLimiter()


PROXY_HEADERS = ("cf-connecting-ip", "x-forwarded-for", "x-real-ip")
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "local", "testclient"}


def via_tunnel(request) -> bool:
    """True when the request came through an internet tunnel (share-online.bat / Cloudflare): the tunnel connects
    from this laptop, so such visitors must NOT be treated as someone sitting at the laptop."""
    headers = getattr(request, "headers", None) or {}
    return any(h in headers for h in PROXY_HEADERS)


def client_ip(request) -> str:
    if request is None or getattr(request, "client", None) is None:
        return "local"
    host = request.client.host
    if host in LOCAL_HOSTS and via_tunnel(request):   # only trust these headers from the local tunnel
        fwd = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "").split(",")[0]
        return (fwd or "").strip() or "tunnel"
    return host
