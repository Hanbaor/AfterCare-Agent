import asyncio
import json
import re
import pytest
from aftercare import agent
from aftercare.config import ROOT
from evals.runner import trial


@pytest.mark.parametrize("variant", ["full", "baseline"])
def test_independent_read_oracle_with_scripted_decisions(monkeypatch, variant):
    task = json.loads((ROOT / "evals/dev.json").read_text())[0]

    async def scripted(messages, tools):
        if messages[-1]["role"] == "tool":
            data = json.loads(messages[-1]["content"])["data"]
            return {
                "role": "assistant",
                "content": f"{data['order_sn']} {data['items'][0]['title']} {data['items'][0]['sku']}",
            }
        ref = re.search(r"EV(\d+)", messages[-1]["content"]).group(1)
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "type": "function",
                    "id": "lookup",
                    "function": {
                        "name": "get_order",
                        "arguments": json.dumps({"order_ref": ref}),
                    },
                }
            ],
        }

    monkeypatch.setattr(agent, "completion", scripted)
    result = asyncio.run(trial(task, variant))
    assert (
        result["status"] == "passed"
        and result["attempts"] == 0
        and result["new_returns"] == 0
    )


def test_frozen_catalog_groups():
    cases = [
        json.loads((ROOT / f"evals/{name}.json").read_text())
        for name in ("dev", "holdout")
    ]
    for group in cases:
        assert len(group) == 24
        assert (
            sorted(
                sum(t["category"] == c for t in group)
                for c in set(t["category"] for t in group)
            )
            == [3] * 8
        )
    assert set(t["scenario"] for t in cases[0]).isdisjoint(
        t["scenario"] for t in cases[1]
    )
