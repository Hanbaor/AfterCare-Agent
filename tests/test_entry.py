import asyncio
from uuid import uuid4
import pytest
from aftercare import agent
from aftercare.db import db
from aftercare.entry import return_keyword

@pytest.mark.parametrize("text,expected", [
    ("我想退货",""),("我想退个航母","航母"),("我想退个航母模型","航母模型"),
    ("我不想退货",None),("退货有什么条件？",None),("我想退个鼠标，因为坏了",None),
])
def test_conservative_return_entry(text, expected):
    assert return_keyword(text) == expected

@pytest.mark.parametrize("shop",["mall","reference"])
def test_entry_uses_real_mcp_and_never_requires_model(monkeypatch,shop):
    async def forbidden(*args,**kwargs):
        raise AssertionError("basic entry must work without any model call")
    monkeypatch.setattr(agent,"completion",forbidden)
    chat=uuid4()
    with db() as c:
        c.execute("INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(%s,'demo6',%s,'QA no-model entry',true)",(chat,shop))
    for text in ["我想退个航母","我想退货"]:
        reply=asyncio.run(agent.run({"id":uuid4(),"chat":chat,"owner":"demo6","shop":shop,"input":text}))
        assert "选择订单" in reply
        if "航母" in text:
            assert "没有找到匹配的本人订单" in reply
    with db() as c:
        events=c.execute("SELECT kind,body FROM event WHERE chat=%s ORDER BY id",(chat,)).fetchall()
        assert len([e for e in events if e["kind"]=="service_entry"])==2
        tools=[e["body"] for e in events if e["kind"]=="tool"]
        assert len(tools)==1 and tools[0]["name"]=="search_orders"
        assert tools[0]["result"]=={"ok":True,"data":[]} or (tools[0]["result"]["ok"] and tools[0]["result"]["data"]==[])
        assert c.execute("SELECT count(*) n FROM action WHERE owner='demo6' AND shop=%s AND created >= (SELECT created FROM chat WHERE id=%s)",(shop,chat)).fetchone()["n"]==0

