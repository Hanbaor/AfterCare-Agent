import {chromium,expect} from "@playwright/test";
import {readFileSync,writeFileSync,mkdirSync} from "node:fs";
import {execFileSync} from "node:child_process";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."), out=path.join(root,"artifacts/service-inbox"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const credentials=JSON.parse(readFileSync(path.join(root,".runtime/accounts.json"),"utf8"));
const browser=await chromium.launch(), customer=await browser.newContext({viewport:{width:1366,height:900},locale:"zh-CN"}),staff=await browser.newContext(), fresh=await browser.newContext();
const page=await customer.newPage();page.setDefaultTimeout(20000);
const result={status:"running",mode:"real API + customer/operator browser UI + official MCP client; no model"};
async function api(c,name,data){
 const me=await(await c.request.get(origin+"/api/me")).json();
 const response=data===undefined?await c.request.get(origin+"/api/"+name):await c.request.post(origin+"/api/"+name,{headers:{"X-CSRF":me.csrf},data});
 expect(response.ok()).toBeTruthy();return response.json();
}
try{
 for(const [ctx,name] of [[customer,"demo6"],[staff,"operator"]]){
  const r=await ctx.request.post(origin+"/api/login",{headers:{Origin:origin},data:{name,password:credentials[name],shop:"mall"}});expect(r.ok()).toBe(true);
 }
 const first=await api(customer,"ticket-inbox");
 expect(first.total).toBeGreaterThan(100);
 await page.goto(origin+"/support");
 await expect(page.locator(".support-case")).toHaveCount(20);
 let loaded=20;
 while(loaded<first.total){
  await page.getByRole("button",{name:"加载更多服务记录",exact:true}).click();
  loaded=Math.min(loaded+20,first.total);
  await expect(page.locator(".support-case")).toHaveCount(loaded);
 }
 const ids=await page.locator(".case-reference").allTextContents();
 expect(new Set(ids).size).toBe(first.total);
 await page.locator(".support-case").last().click();
 const lastId=new URL(page.url()).searchParams.get("ticket");
 await page.locator("#service-reply").fill("QA 尚未发送的回复草稿");
 await page.getByLabel("查找服务记录").fill(first.items[0].id.slice(0,8));
 await page.getByRole("button",{name:"搜索",exact:true}).click();
 await expect(page.locator(".support-case")).toHaveCount(1);
 await expect(page.locator("#service-reply")).toHaveValue("QA 尚未发送的回复草稿");
 await page.screenshot({path:path.join(out,"customer-desktop.png")});
 await page.setViewportSize({width:390,height:844});await page.goto(origin+"/support");
 await expect(page.getByLabel("查找服务记录")).toBeVisible();
 await page.getByLabel("查找服务记录").fill(lastId);
 await page.getByRole("button",{name:"搜索",exact:true}).click();
 await expect(page.locator(".support-case")).toHaveCount(1);
 await page.screenshot({path:path.join(out,"customer-mobile.png")});
 const consolePage=await staff.newPage();await consolePage.goto(origin+"/console");
 await expect(consolePage.locator(".support-case")).toHaveCount(20);
 await consolePage.getByLabel("筛选商店").selectOption("reference");
 const reference=await api(staff,"ops/ticket-inbox?shop=reference");
 await expect(consolePage.locator(".support-case")).toHaveCount(Math.min(reference.total,20));
 const referenceText=await consolePage.locator(".support-case").allTextContents();
 expect(referenceText.every(t=>t.includes("reference"))).toBe(true);
 await consolePage.screenshot({path:path.join(out,"operator-filter.png")});
 await fresh.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const ticket=await api(fresh,"tickets",{category:"GENERAL",description:"QA 服务列表正文搜索"});
 const unique="INBOX-BODY-"+crypto.randomUUID()+"%_";
 await api(fresh,"tickets/"+ticket.ticket_ref+"/messages",{message:unique,message_id:crypto.randomUUID()});
 const bodySearch=await api(fresh,"ticket-inbox?keyword="+encodeURIComponent(unique));
 expect(bodySearch.total).toBe(1);expect(bodySearch.items[0].id).toBe(ticket.ticket_ref);
 expect((await api(fresh,"ticket-inbox?keyword="+encodeURIComponent("%_"))).total).toBe(1);
 expect((await api(customer,"ticket-inbox?keyword="+encodeURIComponent(unique))).total).toBe(0);
 const badCursor=await fresh.request.get(origin+"/api/ticket-inbox?cursor="+encodeURIComponent(first.next_cursor));
 expect(badCursor.status()).toBe(409);
 const unauthorized=await customer.request.get(origin+"/api/ops/ticket-inbox");expect(unauthorized.status()).toBe(403);
 const mcp=JSON.parse(execFileSync("uv",["run","--locked","python","scripts/probe-ticket-inbox.py"],{cwd:root,encoding:"utf8"}));
 expect(mcp.status).toBe("passed");
 Object.assign(result,{status:"passed",customer_total:first.total,loaded_unique:first.total,reference_total:reference.total,history_search_ticket:ticket.ticket_ref,mcp,
 checks:["all existing 100+ customer tickets reachable","unique stable cursor pages","old record searchable by id","filter keeps unsent reply","mobile defaults to record list","operator shop filter","full public message search","literal percent and underscore query","foreign customer cannot find messages","cross-owner cursor rejected","operator endpoint denies customer"]});
}catch(error){result.status="failed";result.error=String(error);await page.screenshot({path:path.join(out,"failure.png")});throw error;}
finally{writeFileSync(path.join(out,"result.json"),JSON.stringify(result,null,2));await browser.close();}

