import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/shopping-consultation"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN",timezoneId:"Asia/Singapore"}),page=await context.newPage();
page.setDefaultTimeout(30000);
const errors=[];page.on("pageerror",e=>errors.push(e.message));
const report={status:"running",backend:"real mall + MCP + worker",decisions:"explicit transcript routes are deterministic; comparison invokes configured model",benchmark:false};
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const response=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf},data:body});
 expect(response.ok()).toBeTruthy();return response.json();
}
async function send(text,timeout=45000){
 const n=await page.locator(".bubble:not(.mine)").count();
 await page.getByLabel("咨询内容").fill(text);
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(n+1,{timeout});
 return page.locator(".bubble:not(.mine)").last().innerText();
}
async function screenshot(name){await page.screenshot({path:path.join(out,name+".png"),fullPage:false});}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 await page.goto(origin+"/");await page.locator(".floating-help").click();
 expect(await send("我想退货")).toContain("选择订单");
 const cancel=await send("我又不想退货了");
 expect(cancel).toContain("不继续办理");expect(cancel).not.toContain("没有找到");
 await send("你好");
 const buying=await send("我想买个鼠标，有什么推荐的吗？");
 expect(buying).toContain("商城当前在售");
 await expect(page.locator(".catalog-chat-card")).toHaveCount(4);
 const gaming=await send("游戏鼠标");
 expect(gaming).toContain("缺少可核实的游戏性能参数");
 expect(gaming).not.toMatch(/DeathAdder|Arctis|Corsair|Logitech/);
 await send("这些你们商城有吗？");
 const chat=(await api("chats"))[0].id;
 let events=await api("chats/"+chat+"/events");
 const results=events.filter(e=>e.kind==="tool"&&e.body.name==="search_products");
 expect(results.length).toBe(3);
 for(const event of results){
   for(const item of event.body.result.data.items){
     const p=await api("catalog/"+item.id);
     expect(p.name).toBe(item.name);
     expect(p.variants.some(v=>v.stock>0&&v.price_cents===item.price_cents)).toBeTruthy();
   }
 }
 await page.locator(".catalog-chat-results").last().scrollIntoViewIfNeeded();
 await screenshot("actual-products-mobile");
 const href=await page.locator(".catalog-chat-card footer a").last().getAttribute("href");
 expect(href).toMatch(/^\/products\/\d+$/);
 const detailPage=await context.newPage();await detailPage.goto(origin+href);
 await expect(detailPage.locator(".pdp-copy h1")).toBeVisible();await detailPage.close();
 await send("预算50元以内");
 events=await api("chats/"+chat+"/events");
 const budgetResult=events.filter(e=>e.kind==="tool"&&e.body.name==="search_products").at(-1).body.result.data;
 expect(budgetResult.max_price_cents).toBe(5000);
 expect(budgetResult.items.every(p=>p.price_cents<=5000)).toBeTruthy();
 const comparison=await send("帮我比较前两款的游戏性能，只根据商城已有的资料，不要查询订单。",180000);
 expect(comparison).toMatch(/参数|无法|不能|未提供|没有/);
 expect(comparison).not.toMatch(/DeathAdder|Arctis|Corsair|Logitech/);
 await page.setViewportSize({width:1366,height:900});
 await screenshot("consultation-desktop");
 const unknown=await send("有没有雷蛇 DeathAdder V2");
 expect(unknown).toContain("没有找到");
 events=await api("chats/"+chat+"/events");
 expect(events.filter(e=>e.kind==="failure")).toHaveLength(0);
 expect(events.filter(e=>e.kind==="tool"&&["prepare_return_application","commit_return_application","search_orders"].includes(e.body.name))).toHaveLength(0);
 const script="import sys,json;from aftercare.db import db\nwith db() as c: print(json.dumps(c.execute('SELECT outcome,tokens,estimated FROM usage_attempt WHERE task=%s ORDER BY id',(sys.argv[1],)).fetchall()))";
 const usage=JSON.parse(execFileSync("uv",["run","--locked","python","-c",script,chat],{cwd:root,encoding:"utf8"}));
 expect(usage.length).toBeGreaterThan(0);
 expect(errors).toEqual([]);
 Object.assign(report,{status:"passed",chat,comparison,usage,checks:["cancel stops refund lookup","only actual published products recommended","mobile product cards link to real detail","displayed prices and stock match API","gaming specifications not invented","budget respected","unknown brand not silently substituted","live model comparison","no application/order mutations","no browser errors"]});
 writeFileSync(path.join(out,"trace.json"),JSON.stringify(events,null,2));
 console.log(JSON.stringify(report));
}catch(e){report.status="failed";report.error=String(e);await screenshot("failure");throw e;}
finally{writeFileSync(path.join(out,"browser-result.json"),JSON.stringify(report,null,2));await browser.close();}

