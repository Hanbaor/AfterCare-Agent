import {chromium, expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync, writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/service-context"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"}),page=await context.newPage();
page.setDefaultTimeout(30000);
const report={status:"running",mode:"actual browser + worker + MCP; no scripted model, no provider calls"};
async function api(name,data){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=data===undefined?await context.request.get(origin+"/api/"+name):await context.request.post(origin+"/api/"+name,{headers:{"X-CSRF":me.csrf},data});
 expect(r.ok()).toBeTruthy();return r.json();
}
async function say(message){
 const n=await page.locator(".bubble:not(.mine)").count();
 await page.getByLabel("咨询内容").fill(message);
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(n+1,{timeout:45000});
 return page.locator(".bubble:not(.mine)").last().innerText();
}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const ear=await api("tickets",{category:"REPAIR",description:"耳机右侧偶尔断音，咨询检修方式"});
 await api("tickets",{category:"REPAIR",description:"台灯无法充电，咨询检测费用"});
 await page.goto(origin);await page.locator(".floating-help").click();
 await say("查看我的维修服务记录");
 await expect(page.locator(".service-choices article")).toHaveCount(2);
 const reply=await say("第二条的回复呢？");
 expect(reply).toContain("耳机右侧偶尔断音");
 await expect(page.locator(".chat-service-case").last()).toContainText("耳机右侧");
 const chat=(await api("chats"))[0].id;
 await page.reload();await page.locator(".floating-help").click();
 await expect(page.locator(".service-choices article")).toHaveCount(2);
 expect(await say("这个工单有回复吗？")).toContain("耳机右侧偶尔断音");
 const message="QA 请核对右侧接线 "+crypto.randomUUID();
 await say("补充说明："+message);
 const detail=await api("tools/get_service_request",{ticket_ref:ear.ticket_ref});
 expect(detail.messages.filter(m=>m.body===message)).toHaveLength(1);
 const count="import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
 const attempts=Number(execFileSync("uv",["run","--locked","python","-c",count,chat],{cwd:root,encoding:"utf8"}).trim());
 expect(attempts).toBe(0);
 await page.locator(".bubble:not(.mine)").last().scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,"followup-mobile.png")});
 writeFileSync(path.join(out,"browser-events.json"),JSON.stringify(await api("chats/"+chat+"/events"),null,2));
 Object.assign(report,{status:"passed",chat,ticket:ear.ticket_ref,model_attempts:attempts,checks:["list actual repair tickets","ordinal reads displayed second record","refresh keeps selected service context","follow-up re-reads latest owned record","message saved to current selected ticket"]});
}catch(e){report.status="failed";report.error=String(e);await page.screenshot({path:path.join(out,"browser-failure.png")});throw e;}
finally{writeFileSync(path.join(out,"browser-result.json"),JSON.stringify(report,null,2));await browser.close();}

