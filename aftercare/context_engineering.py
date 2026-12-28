"""2026 Context Engineering Kernel: Observation Masking & Prefix-Cache-Safe Layering.

Implements two key 2025-2026 production agent techniques:
1. Observation Masking ("The Complexity Trap", OpenReview 2025 / Anthropic Context Engineering):
   Deterministically masks stale bulky tool observations beyond the most recent window,
   preventing Context Rot & 65KB payload overflows at 0 extra LLM cost.
2. Stable-to-Volatile Prefix-Cache Layering (Manus / Anthropic KV-Cache Pattern):
   Keeps the immutable static SYSTEM prompt at token 0 cleanly separated from volatile
   per-turn metadata (timestamps, CoALA memory, HippoRAG 2 graph, ACE playbook).
"""

from __future__ import annotations

import json
from typing import Any


def _summarize_tool_json(raw: str) -> str:
    """Create a compact deterministic digest of a bulky historical tool JSON payload."""
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return json.dumps(
            {
                "_masked_observation": True,
                "preview": raw[:140].strip(),
                "original_chars": len(raw),
            },
            ensure_ascii=False,
        )

    if isinstance(parsed, dict):
        data = parsed.get("data")
        digest: dict[str, Any] = {
            "_masked_observation": True,
            "ok": parsed.get("ok"),
            "original_chars": len(raw),
        }
        if isinstance(data, dict):
            for key in ("action_ref", "state", "order_ref", "order_item_ref", "ticket_ref", "total", "count"):
                if key in data:
                    digest[key] = data[key]
            for list_key in ("items", "orders", "products", "sources", "applications", "tasks"):
                if isinstance(data.get(list_key), list):
                    digest[f"{list_key}_count"] = len(data[list_key])
            digest["data_keys"] = list(data.keys())[:8]
        elif isinstance(data, list):
            digest["items_count"] = len(data)
        else:
            digest["keys"] = list(parsed.keys())[:8]
        return json.dumps(digest, ensure_ascii=False)

    return json.dumps(
        {"_masked_observation": True, "type": type(parsed).__name__, "original_chars": len(raw)},
        ensure_ascii=False,
    )


def mask_stale_observations(
    messages: list[dict[str, Any]],
    *,
    keep_recent_tools: int = 2,
    min_chars: int = 700,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Mask verbose historical tool observations while keeping the latest N verbatim."""
    tool_indices = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    protected = set(tool_indices[-keep_recent_tools:]) if keep_recent_tools > 0 else set()

    out: list[dict[str, Any]] = []
    masked_count = 0
    chars_saved = 0

    for idx, msg in enumerate(messages):
        if msg.get("role") == "tool" and idx not in protected:
            content = str(msg.get("content") or "")
            if len(content) >= min_chars and '"_masked_observation": true' not in content:
                compact = _summarize_tool_json(content)
                if len(compact) < len(content):
                    new_msg = dict(msg)
                    new_msg["content"] = compact
                    out.append(new_msg)
                    masked_count += 1
                    chars_saved += len(content) - len(compact)
                    continue
        out.append(msg)

    return out, {
        "masked_count": masked_count,
        "chars_saved": chars_saved,
        "tokens_saved_est": chars_saved // 3,
    }


def layer_prefix_cache_messages(
    messages: list[dict[str, Any]],
    *,
    static_prefix: str,
) -> list[dict[str, Any]]:
    """Separate immutable static SYSTEM prompt (token 0) from volatile per-turn context for KV-cache hits."""
    if not messages or messages[0].get("role") != "system":
        return messages
    full_sys = str(messages[0].get("content") or "")
    if not static_prefix or not full_sys.startswith(static_prefix):
        return messages
    volatile_tail = full_sys[len(static_prefix) :].strip()
    if not volatile_tail:
        return messages
    layered = [
        {**messages[0], "content": static_prefix},
        {"role": "system", "content": volatile_tail},
        *messages[1:],
    ]
    return layered
