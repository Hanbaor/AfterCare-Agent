from .agent import completion
from .config import required


async def check():
    for name in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        required(name)
    tool = {
        "type": "function",
        "function": {
            "name": "inspect_sample",
            "description": "Return one harmless test value",
            "parameters": {
                "type": "object",
                "properties": {"value": {"type": "string", "enum": ["ok"]}},
                "required": ["value"],
                "additionalProperties": False,
            },
        },
    }
    r = await completion(
        [
            {
                "role": "user",
                "content": "Call inspect_sample with value ok. This is a protocol preflight.",
            }
        ],
        [tool],
    )
    import json

    fn = r["tool_calls"][0]["function"]
    if fn["name"] != "inspect_sample" or json.loads(fn["arguments"]) != {"value": "ok"}:
        raise RuntimeError("模型未按指定 schema 调用预检工具")
    return {"tool_call": "passed", "model": required("LLM_MODEL")}
