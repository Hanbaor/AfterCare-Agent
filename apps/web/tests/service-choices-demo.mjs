import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/model-context"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"}),page=await context.newPage();
page.setDefaultTimeout(25000);
const report={status:"running",mode:"UI event replay of actual MCP query response; actual worker/MCP selection; no model"};
async function api(name,data){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=data===undefined?await context.request.get(origin+"/api/"+name):await context.request.post(origin+"/api/"+name,{headers:{"X-CSRF":me.csrf},data});
 expect(r.ok()).toBeTruthy();return r.json();
}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const me=await api("me");
 for(const description of ["QA 耳机维修进度","QA 台灯维修进度"])await api("tickets",{category:"REPAIR",description});
 const records=await api("tools/search_service_requests",{category:"REPAIR",limit:10});
 const chat=crypto.randomUUID();
 const seed="import json,sys;from aftercare.db import db,emit,scope\nd=json.loads(sys.argv[1]);s=scope(d['owner'],'mall')\nwith db() as c:\n c.execute(\"INSERT INTO chat(id,owner,shop,title) VALUES(%s,%s,'mall','QA service choices UI')\",(d['chat'],d['owner']))\n emit(c,s,'tool',{'name':'search_service_requests','job_id':'ui-presentation-replay','result':{'ok':True,'data':d['records']}},d['chat'])";
 execFileSync("uv",["run","--locked","python","-c",seed,JSON.stringify({chat,owner:me.owner,records})],{cwd:root});
 await page.goto(origin+"/orders?chat="+chat);
 await expect(page.locator(".service-choices article")).toHaveCount(2);
 await page.locator(".service-choices").scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,"service-choices-mobile.png")});
 await page.locator(".service-choices").getByRole("button",{name:"查看回复",exact:true}).nth(1).click();
 await expect(page.locator(".chat-service-case")).toContainText(records.items[1].subject);
 await expect(page.locator(".bubble:not(.mine)").last()).toContainText("没有查到客服的公开回复");
 const events=await api("chats/"+chat+"/events");
 const actual=events.filter(e=>e.body.name==="get_service_request").at(-1).body.result.data;
 expect(actual.ticket_ref).toBe(records.items[1].id);
 const usage="import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
 const attempts=Number(execFileSync("uv",["run","--locked","python","-c",usage,chat],{cwd:root,encoding:"utf8"}).trim());
 expect(attempts).toBe(0);
 Object.assign(report,{status:"passed",chat,selected_ticket:actual.ticket_ref,model_attempts:attempts,selection_saved:true});
 await page.locator(".chat-service-case").scrollIntoViewIfNeeded();await page.screenshot({path:path.join(out,"service-detail-mobile.png")});
}catch(e){report.status="failed";report.error=String(e);await page.screenshot({path:path.join(out,"service-ui-failure.png")});throw e;}
finally{writeFileSync(path.join(out,"service-ui.json"),JSON.stringify(report,null,2));await browser.close();}

