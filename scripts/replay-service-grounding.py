"""Replay recorded faulty model drafts against real owned service data. No model calls."""

import asyncio
import json
from uuid import uuid4
from aftercare import agent
from aftercare.config import ROOT
from aftercare.db import db, emit, scope

source = ROOT / "artifacts/model-context/service-probe-20261107T133350Z.json"
recorded = json.loads(source.read_text())
owner, chat = recorded["owner"], uuid4()
s = scope(owner, "mall")
ear, lamp = recorded["fixture_tickets"][:2]
with db() as c:
    c.execute("INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,%s,'mall','QA replay service grounding',true)", (chat,owner))
sequence = [
    {"role":"assistant","content":None,"tool_calls":[{"id":"lookup","type":"function","function":{"name":"search_service_requests","arguments":json.dumps({"keyword":"耳机左边没声音","category":"COMPLAINT"})}}]},
    {"role":"assistant","content":recorded["turns"][0]["reply"]},
    {"role":"assistant","content":"这张工单已经免费修好了。"},
    {"role":"assistant","content":None,"tool_calls":[{"id":"detail","type":"function","function":{"name":"get_service_request","arguments":json.dumps({"ticket_ref":ear})}}]},
    {"role":"assistant","content":"这张工单已经免费修好了。"},
    {"role":"assistant","content":recorded["turns"][2]["reply"]},
]
async def scripted(*args, **kwargs):
    if not sequence: raise AssertionError("unexpected extra decision")
    return sequence.pop(0)
agent.completion = scripted
results=[]
for text, expected in zip([r["input"] for r in recorded["turns"]],[ear,ear,lamp]):
    job={"id":uuid4(),"chat":chat,"owner":owner,"shop":"mall","input":text}
    with db() as c:
        c.execute("INSERT INTO job(id,chat,input,state) VALUES(%s,%s,%s,'DONE')",(job["id"],chat,text))
        emit(c,s,"user",{"message":text},chat)
    reply=asyncio.run(agent.run(job))
    with db() as c:
        emit(c,s,"assistant",{"message":reply,"job_id":str(job["id"])},chat)
        reads=c.execute("SELECT body FROM event WHERE chat=%s AND body->>'job_id'=%s AND body->>'name'='get_service_request'",(chat,str(job["id"]))).fetchall()
    assert any(r["body"]["result"].get("ok") and r["body"]["result"]["data"]["ticket_ref"]==expected for r in reads)
    results.append({"input":text,"reply":reply,"verified_ticket":expected})
assert "尚未确认维修费用" in results[0]["reply"] and "尚未确认维修费用" in results[1]["reply"]
assert "没有查到客服的公开回复" in results[2]["reply"] and "另一台设备" not in results[2]["reply"]
with db() as c:
    attempts=c.execute("SELECT count(*) n FROM usage_attempt WHERE task=%s",(str(chat),)).fetchone()["n"]
assert attempts==0 and not sequence
report={"status":"passed","type":"scripted model-draft replay with real MCP reads; not a real-model score","source_recording":str(source.relative_to(ROOT)),"chat":str(chat),"model_attempts":attempts,"draft_sources":["recorded model reply","synthetic false-completion claim","recorded model reply"],"turns":results}
(ROOT/"artifacts/model-context/grounding-replay.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))

