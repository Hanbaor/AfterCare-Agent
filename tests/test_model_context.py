import json
from copy import deepcopy

from aftercare.model_context import messages_for_model, snapshot, tool_view, clean_schema


def test_policy_body_amount_state_and_latest_staff_reply_survive():
    value = {"ok": True, "trace_id": "audit", "data": {
        "state": "UNKNOWN", "amount_cents": 14700, "order_item_ref": "L-3",
        "sources": [{"clause": "P01-1", "version": "demo-v2", "body": "收货后7天", "content_hash": "audit"}],
        "messages": [{"id": str(i), "body": "原话"} for i in range(20)],
        "latest_operator_message": {"id": "1", "body": "尚未确认费用"},
    }}
    before = deepcopy(value)
    out = tool_view("get_service_request", value)
    assert value == before
    assert out["data"]["sources"][0]["body"] == "收货后7天"
    assert out["data"]["amount_cents"] == 14700 and out["data"]["state"] == "UNKNOWN"
    assert out["data"]["latest_operator_message"]["body"] == "尚未确认费用"
    assert len(out["data"]["messages"]) == 6


def test_only_the_exact_tool_result_is_deduplicated():
    value = {"ok": True, "data": {"action_ref": "a", "state": "WAITING_APPROVAL"}}
    messages = [
        {"role": "assistant", "tool_calls": [{"id": "one", "function": {"name": "get_action"}}]},
        {"role": "tool", "tool_call_id": "one", "content": json.dumps(value)},
    ]
    projected, represented = messages_for_model(messages)
    assert len(projected) == 2 and projected[1]["tool_call_id"] == "one"
    assert snapshot({"get_action": value}, {"get_action": value}, represented) == {}
    newer = {"ok": True, "data": {"action_ref": "a", "state": "SUCCEEDED"}}
    assert snapshot({"get_action": newer}, {"get_action": newer}, represented)["get_action"]["result"]["data"]["state"] == "SUCCEEDED"
    assert snapshot({"get_action": newer})["get_action"]["freshness"] == "previous_turn_recheck_state"


def test_schema_fields_and_constraints_are_not_presentation_metadata():
    schema = {"type": "object", "title": "Request", "required": ["title"],
              "additionalProperties": False, "properties": {"title": {"type": "string", "minLength": 1, "maxLength": 80}, "quantity": {"type": "integer", "minimum": 1, "maximum": 99}}}
    out = clean_schema(schema)
    assert out["properties"] == schema["properties"]
    assert out["required"] == ["title"] and out["additionalProperties"] is False
    assert "title" not in out

