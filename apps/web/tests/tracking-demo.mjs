import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/tracking"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"});
const page=await context.newPage();page.setDefaultTimeout(30000);
const report={status:"running",mode:"actual customer UI + worker + MCP + mall; no mocked model",checks:[]};
async function api(name,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+name):await context.request.post(origin+"/api/"+name,{headers:{"X-CSRF":me.csrf},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
async function say(text){
 const n=await page.locator(".bubble:not(.mine)").count();
 await page.getByLabel("咨询内容").fill(text);await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(n+1,{timeout:45000});
 return page.locator(".bubble:not(.mine)").last().innerText();
}
try {
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 for(const sku of ["AC-SKU-18","AC-SKU-02"]) await api("shopping/cart",{sku,previous:0,quantity:1});
 const cart=await api("shopping/cart");
 const order=await api("shopping/checkout",{operation:crypto.randomUUID(),version:cart.version});
 await api("shopping/pickup/"+order.order_ref,{});
 const lines=(await api("tools/get_order",{order_ref:order.order_ref})).items;
 for(const l of lines){
  const draft=await api("tools/prepare_return_application",{order_item_ref:l.order_item_ref,reason_code:"QUALITY",reason:"QA 商品功能异常"});
  await api("confirm/"+draft.action_ref,{version:draft.version,hash:draft.hash,approve:true});
  const result=await api("tools/commit_return_application",{action_ref:draft.action_ref});expect(result.state).toBe("SUCCEEDED");
 }
 await page.goto(origin);await page.locator(".floating-help").click();
 await say("我想查一下退款进度");
 const choices=page.locator(".tracking-choices").last();
 await expect(choices.locator("article")).toHaveCount(2);
 await choices.scrollIntoViewIfNeeded();await page.screenshot({path:path.join(out,"choose-mobile.png")});
 const before=await page.locator(".bubble:not(.mine)").count();
 await choices.getByRole("button",{name:"查询进度",exact:true}).nth(1).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(before+1,{timeout:45000});
 expect(await page.locator(".bubble:not(.mine)").last().innerText()).toContain("待商家审核");
 expect(await say("这个退款到账了吗？")).toContain("还不是退款获批或到账");
 await say("请人工核实这笔售后");
 let tickets=await api("tools/list_service_requests",{});
 expect(tickets).toHaveLength(1);
 const ticket=await api("tools/get_service_request",{ticket_ref:tickets[0].id});
 await say("麻烦帮我联系人工客服");
 tickets=await api("tools/list_service_requests",{});expect(tickets).toHaveLength(1);
 expect(await say("怎么转人工")).toContain("输入框旁");
 expect((await api("tools/list_service_requests",{}))).toHaveLength(1);
 const serviceCard=page.locator(".chat-service-case").last();
 await serviceCard.getByRole("button",{name:"补充说明 / 图片",exact:true}).click();
 await serviceCard.getByLabel("补充给客服").fill("QA 请核对原售后状态，不要重新提交申请。");
 await serviceCard.getByRole("button",{name:"发送补充",exact:true}).click();
 await expect(serviceCard).toContainText("补充已发送");
 const recent=await api("tools/get_service_request",{ticket_ref:tickets[0].id});
 expect(recent.messages.filter(m=>m.body==="QA 请核对原售后状态，不要重新提交申请。")).toHaveLength(1);
 await expect(serviceCard.getByRole("button",{name:"上传问题图片",exact:true})).toBeVisible();
 await serviceCard.getByLabel("选择问题图片").setInputFiles({name:"QA-页面凭证.png",mimeType:"image/png",buffer:await choices.screenshot()});
 await expect.poll(async()=> (await api("tools/get_service_request",{ticket_ref:tickets[0].id})).attachments.length).toBe(1);
 await expect(serviceCard.locator(".care-attachment img")).toHaveCount(1);

 const chat=(await api("chats"))[0].id;
 const count="import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
 const modelAttempts=Number(execFileSync("uv",["run","--locked","python","-c",count,chat],{cwd:root,encoding:"utf8"}).trim());
 expect(modelAttempts).toBe(0);
 expect((await api("tools/list_after_sales",{order_ref:order.order_ref})).applications).toHaveLength(2);
 await serviceCard.scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,"handoff-mobile.png")});
 await page.setViewportSize({width:1366,height:900});await page.reload();
 await page.locator(".floating-help").click();
 await expect(page.locator(".tracking-choices")).toBeVisible();
 await page.screenshot({path:path.join(out,"restored-desktop.png")});
 Object.assign(report,{status:"passed",chat,ticket:ticket.ticket_ref,model_attempts:modelAttempts,
 checks:["owned applications offered as product cards","click selects actual application","follow-up keeps selected record","status does not imply money received","explicit human request creates one persistent ticket","repeated request reuses same ticket","how-to question does not register another","refresh and reopening restores history","inline follow-up is stored on the original ticket","image upload is persisted on the same private service ticket"]});
 writeFileSync(path.join(out,"trace.json"),JSON.stringify(await api("chats/"+chat+"/events"),null,2));
} catch(e){report.status="failed";report.failure=String(e);await page.screenshot({path:path.join(out,"failure.png")});throw e;}
finally{writeFileSync(path.join(out,"result.json"),JSON.stringify(report,null,2));await browser.close();}

