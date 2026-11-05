import {chromium,expect} from "@playwright/test";
import {mkdirSync,writeFileSync} from "node:fs";
import {execFileSync} from "node:child_process";
import path from "node:path";
const origin="http://localhost:8780",root=path.resolve(import.meta.dirname,"../../.."),live=process.argv.includes("--live"),out=path.join(root,"artifacts/customer-chat"+(live?"-live":""));
mkdirSync(out,{recursive:true});
const report={status:"running",code_commit:execFileSync("git",["rev-parse","HEAD"],{cwd:root,encoding:"utf8"}).trim(),live_model:live,source_tree_clean:!execFileSync("git",["diff","HEAD","--","aftercare","apps/web/src","integrations/mall","uv.lock","apps/web/package-lock.json"],{cwd:root,encoding:"utf8"}).trim(),benchmark:false,checks:[]};
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN",timezoneId:"Asia/Singapore",isMobile:true,hasTouch:true});
const page=await context.newPage(),errors=[];page.setDefaultTimeout(20000);page.on("pageerror",e=>errors.push(e.message));
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf,Origin:origin},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
async function shot(name){await page.screenshot({path:path.join(out,name+".png"),fullPage:true});}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 for(const sku of ["AC-SKU-01","AC-SKU-02"]){
   const preview=await api("shopping/preview?sku="+sku+"&quantity=1");
   const order=await api("shopping/buy-now",{operation:crypto.randomUUID(),version:preview.version,sku,quantity:1});
   await api("shopping/pickup/"+order.order_ref,{});
 }
 await page.goto(origin+"/orders");
 await page.locator(".floating-help").click();
 await expect(page.getByRole("heading",{name:"你好，有什么可以帮你？"})).toBeVisible();
 await shot("welcome-mobile");
 await page.getByRole("button",{name:"选择订单",exact:true}).click();
 await expect(page.locator(".picker-product")).toHaveCount(2);
 await shot("picker-mobile");
 await page.getByLabel("在客服中搜索订单").fill("没有买过的商品XYZ");
 await page.locator(".picker-search button").click();
 await expect(page.getByRole("heading",{name:"未找到对应订单"})).toBeVisible();
 await page.getByLabel("在客服中搜索订单").fill("耳机");
 await page.locator(".picker-search button").click();
 await expect(page.locator(".picker-product")).toHaveCount(1);
 await expect(page.locator(".picker-product")).toContainText("雾银灰");
 await page.locator(".picker-product").click();
 await expect(page.locator(".context-chip")).toContainText("无线耳机 · 雾银灰");
 await expect(page.getByLabel("咨询内容")).toHaveValue("");
 await shot("selected-mobile");
 // Compact visual viewport approximates keyboard space; this is not an iOS device test.
 await page.setViewportSize({width:390,height:480});
 await page.getByLabel("咨询内容").focus();
 const composer=await page.locator(".compose").boundingBox();
 expect(composer.y+composer.height).toBeLessThanOrEqual(481);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await shot("compact-viewport");
 await page.setViewportSize({width:1366,height:900});
 await shot("selected-desktop");
 if(live){
   await page.getByLabel("咨询内容").fill("这件耳机想退货，可以吗？先帮我查一下退货条件，暂时不要替我提交申请。");
   await page.getByRole("button",{name:"发送",exact:true}).click();
   await expect(page.locator(".bubble:not(.mine)")).toHaveCount(1,{timeout:180000});
   const chats=await api("chats"),chat=chats[0].id,events=await api("chats/"+chat+"/events");
   writeFileSync(path.join(out,"trace.json"),JSON.stringify(events,null,2));
   const tools=events.filter(e=>e.kind==="tool").map(e=>({name:e.body.name,ok:e.body.result?.ok}));
   expect(tools.some(t=>t.name==="check_return_eligibility"&&t.ok)).toBeTruthy();
   expect(tools.some(t=>t.name==="search_after_sales_policy"&&t.ok)).toBeTruthy();
   const sales=await api("tools/list_after_sales",{});
   expect(sales.applications).toHaveLength(0);
   const reply=events.filter(e=>e.kind==="assistant").at(-1).body.message;
   expect(reply).toMatch(/退货/);
   Object.assign(report,{chat,tools,reply,application_count:0});
   await shot("real-conversation-desktop");
   await page.setViewportSize({width:390,height:844});await shot("real-conversation-mobile");
 }
 await page.getByRole("button",{name:"选择订单",exact:true}).click();
 await expect(page.locator(".picker-product")).toHaveCount(2);
 let failed=false;
 await page.route("**/api/shopping/orders?*",async route=>{if(!failed){failed=true;await route.abort("failed");}else await route.continue();});
 await page.getByLabel("在客服中搜索订单").fill("保温杯");
 await page.locator(".picker-search button").click();
 await expect(page.locator(".chat-order-picker [role=alert]")).toBeVisible();
 await page.locator(".chat-order-picker").getByRole("button",{name:"重试",exact:true}).click();
 await expect(page.locator(".picker-product")).toHaveCount(1);
 await expect(page.locator(".picker-product")).toContainText("保温杯");
 await page.unrouteAll();
 expect(errors).toEqual([]);
 report.checks=["real owned orders and SKU labels","search empty results","select item into new conversation","compact viewport input remains visible","desktop/mobile screenshots","temporary read failure and explicit retry","zero browser errors"];
 report.status="passed";console.log(JSON.stringify(report));
}catch(e){report.status="failed";report.failure=String(e);await shot("failure");throw e;}
finally{writeFileSync(path.join(out,"result.json"),JSON.stringify(report,null,2));await browser.close();}
