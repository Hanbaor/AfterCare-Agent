"""One real model tool-selection smoke check. Not an Agent benchmark."""
import asyncio,json,subprocess
from uuid import uuid4
import httpx
from aftercare import agent
from aftercare.client import client
from aftercare.db import db
from aftercare.config import ROOT

async def main():
    task="assistance-smoke-"+str(uuid4())
    report={"code":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
            "task":task,"type":"one actual model request, read-only MCP get_cart","benchmark":False}
    with httpx.Client(base_url="http://localhost:8780",trust_env=False) as browser:
        browser.post("/api/shopping/experience",headers={"Origin":"http://localhost:8780"},json={}).raise_for_status()
        owner=browser.get("/api/me").json()["owner"]
    agent.model_task.set(task)
    try:
        async with client(owner,"mall") as sdk:
            found=await sdk.list_tools()
            schemas=[{"type":"function","function":{"name":t.name,"description":t.description,"parameters":t.input_schema}} for t in found.tools]
            reply=await agent.completion([{"role":"user","content":"请使用 get_cart 查询我本人的购物车。只查询，不修改、不下单。"}],schemas)
            calls=reply.get("tool_calls") or []
            assert len(calls)==1 and calls[0]["function"]["name"]=="get_cart"
            args=json.loads(calls[0]["function"]["arguments"])
            assert args=={}
            result=(await sdk.call_tool("get_cart",args)).structured_content
            assert result["ok"] and result["data"]["lines"]==[]
            report.update(status="passed",discovered_tools=len(found.tools),tool="get_cart",empty_cart_verified=True)
    except Exception as exc:
        report.update(status="failed",exception=type(exc).__name__)
    with db() as c:
        report["usage"]=c.execute("SELECT outcome,tokens,estimated FROM usage_attempt WHERE task=%s ORDER BY id",(task,)).fetchall()
    (ROOT/"artifacts/customer-assistance/model-smoke.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))
    return report["status"]=="passed"

if __name__=="__main__":
    raise SystemExit(0 if asyncio.run(main()) else 1)

