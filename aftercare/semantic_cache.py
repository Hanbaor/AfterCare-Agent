"""2026 Thread-Safe Bounded TTL Semantic & Knowledge-Graph Result Cache.

Accelerates repeated hybrid pgvector searches & HippoRAG 2 PPR traversals from ~100ms to <0.5ms
while tracking live hit-rate & saved latency telemetry and supporting instant invalidation
on merchant price/stock updates or ACE Sleep-Time Compute graph refreshes.
"""

from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from typing import Any


class _BoundedTTLCache:
    def __init__(self, max_entries: int = 256) -> None:
        self._max = max_entries
        self._lock = threading.Lock()
        self._store: OrderedDict[str, tuple[float, float, Any]] = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.saved_ms = 0.0

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.misses += 1
                return None
            exp, orig_ms, val = entry
            if exp < now:
                self._store.pop(key, None)
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            self.saved_ms += orig_ms
            return copy.deepcopy(val)

    def put(self, key: str, value: Any, *, ttl_seconds: float, compute_ms: float = 80.0) -> None:
        exp = time.monotonic() + ttl_seconds
        with self._lock:
            self._store[key] = (exp, max(0.0, compute_ms), copy.deepcopy(value))
            self._store.move_to_end(key)
            while len(self._store) > self._max:
                self._store.popitem(last=False)

    def clear(self) -> int:
        with self._lock:
            n = len(self._store)
            self._store.clear()
            return n

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            rate = round(100.0 * self.hits / total, 1) if total > 0 else 0.0
            return {
                "entries": len(self._store),
                "max_entries": self._max,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate_pct": rate,
                "saved_ms": round(self.saved_ms),
            }


SEARCH_CACHE = _BoundedTTLCache(max_entries=256)
KG_CACHE = _BoundedTTLCache(max_entries=256)
BROWSE_CACHE = _BoundedTTLCache(max_entries=160)
RIG_CACHE = _BoundedTTLCache(max_entries=128)


def invalidate_all() -> dict[str, int]:
    """Invalidate semantic search, browse, rig & HippoRAG 2 caches immediately after catalog/KG mutations."""
    return {
        "search_cleared": SEARCH_CACHE.clear(),
        "kg_cleared": KG_CACHE.clear(),
        "browse_cleared": BROWSE_CACHE.clear(),
        "rig_cleared": RIG_CACHE.clear(),
    }


def cache_stats() -> dict[str, Any]:
    s = SEARCH_CACHE.stats()
    k = KG_CACHE.stats()
    b = BROWSE_CACHE.stats()
    r = RIG_CACHE.stats()
    total_hits = s["hits"] + k["hits"] + b["hits"] + r["hits"]
    total_reqs = total_hits + s["misses"] + k["misses"] + b["misses"] + r["misses"]
    return {
        "search": s,
        "kg": k,
        "browse": b,
        "rig": r,
        "overall_hit_rate_pct": round(100.0 * total_hits / total_reqs, 1) if total_reqs > 0 else 0.0,
        "total_saved_ms": s["saved_ms"] + k["saved_ms"] + b["saved_ms"] + r["saved_ms"],
        "total_entries": s["entries"] + k["entries"] + b["entries"] + r["entries"],
    }
