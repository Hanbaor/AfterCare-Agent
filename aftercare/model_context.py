"""Model-facing projections. Full MCP results remain unchanged in the ledger/checkpoint."""

import json


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def signature(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def project(value):
    if isinstance(value, list):
        return [project(row) for row in value]
    if not isinstance(value, dict):
        return value
    # Audit identity is kept outside model input. Business references, content, dates,
    # amounts, eligibility and application state are deliberately not removed.
    return {
        key: project(item)
        for key, item in value.items()
        if key not in {"trace_id", "content_hash", "verified_steps"}
    }


def tool_view(name, value):
    result = project(value)
    data = result.get("data") if isinstance(result, dict) else None
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        # Latest staff reply is separately provided by the service even when it is
        # outside this window. The full public thread remains available in the UI.
        messages = data["messages"]
        if len(messages) > 6:
            data["messages"] = messages[-6:]
            data["model_message_window"] = {
                "shown": 6,
                "omitted_from_this_result": len(messages) - 6,
                "note": "这是最近沟通窗口，不是完整历史。摘要不能证明更早消息不存在。",
            }
    return result


def references(value):
    if isinstance(value, list):
        return [references(row) for row in value[:10]]
    if not isinstance(value, dict):
        return value
    keys = {
        "id",
        "action_ref",
        "application",
        "application_ref",
        "ticket_ref",
        "order_ref",
        "order_item_ref",
        "order_sn",
        "title",
        "name",
        "subject",
        "sku",
        "variant_label",
        "confirmation_url",
    }
    result = {key: item for key, item in value.items() if key in keys}
    for key in ("data", "items", "proposal", "product", "applications", "pending"):
        if isinstance(value.get(key), (list, dict)):
            result[key] = references(value[key])
    return result


def messages_for_model(messages):
    calls = {}
    projected = []
    represented = set()
    for message in messages:
        for call in message.get("tool_calls") or []:
            calls[call["id"]] = call["function"]["name"]
        if message.get("role") == "tool":
            name = calls.get(message.get("tool_call_id"))
            try:
                value = json.loads(message.get("content") or "")
            except (ValueError, TypeError):
                projected.append(dict(message))
                continue
            if name:
                # Deduplicate by exact result, not merely tool name: two different
                # quotes or revisions from the same tool must not erase each other.
                represented.add((name, signature(value)))
                message = {**message, "content": dump(tool_view(name, value))}
        projected.append(dict(message))
    return projected, represented


def snapshot(evidence, observed=None, represented=None, limit=9000):
    observed = observed or {}
    represented = represented or set()
    keys = list(dict.fromkeys([*reversed(observed), *reversed(evidence)]))
    memory = {}
    omitted = []
    for name in keys:
        value = observed.get(name) or evidence.get(name)
        if not value or (name, signature(value)) in represented:
            continue
        fresh = observed.get(name) == value
        entry = {
            "freshness": "current_turn" if fresh else "previous_turn_recheck_state",
            "result": tool_view(name, value),
        }
        candidate = {**memory, name: entry}
        if len(dump(candidate)) > limit:
            entry = {
                "freshness": "reference_only_requery",
                "result": references(value),
                "note": "仅保留定位引用，事实已省略；需要时重新调用原工具。",
            }
            if len(dump({**memory, name: entry})) > limit:
                omitted.append(name)
                continue
        memory[name] = entry
    if omitted:
        memory["_omitted_tools"] = omitted
    return memory


def clean_schema(node):
    if isinstance(node, list):
        return [clean_schema(value) for value in node]
    if not isinstance(node, dict):
        return node
    result = {}
    for key, value in node.items():
        if key in {"title", "examples"}:
            continue
        # Property names are API fields, not schema metadata.
        result[key] = (
            {name: clean_schema(schema) for name, schema in value.items()}
            if key in {"properties", "$defs"} and isinstance(value, dict)
            else clean_schema(value)
        )
    return result


def schemas_for_model(schemas):
    return [
        {
            **entry,
            "function": {
                **entry["function"],
                "parameters": clean_schema(entry["function"]["parameters"]),
            },
        }
        for entry in schemas
    ]
