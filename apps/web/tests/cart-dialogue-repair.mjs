import {chromium,expect} from "@playwright/test";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const origin="http://localhost:8780",out=path.resolve(import.meta.dirname,"../../../artifacts/conversation-repair/browser");
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"});
const page=await context.newPage();page.setDefaultTimeout(30000);
const report={status:"running",execution:"WSL Chromium mobile viewport; actual mall + MCP + worker; no scripted model",checks:[]};
const errors=[];page.on("pageerror",e=>errors.push(e.message));
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
async function say(text){
 const n=await page.locator(".bubble:not(.mine)").count();
 await page.getByLabel("咨询内容").fill(text);
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(n+1,{timeout:60000});
 return page.locator(".bubble:not(.mine)").last().innerText();
}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 await page.goto(origin);await page.locator(".floating-help").click();
 const first=await say("我想买点东西，有什么推荐的吗");
 expect(first).toContain("给自己用");
 await expect(page.locator(".catalog-chat-card")).toHaveCount(3);
 expect(await page.locator(".chat-feed").innerText()).not.toContain("没有可展示");
 await say("预算两百以内");
 const mouse=await say("鼠标");
 expect(mouse).toContain("鼠标");
 const cards=page.locator(".catalog-chat-results").last();
 await cards.getByRole("button",{name:"加入购物车",exact:true}).first().click();
 const card=page.locator(".cart-assistance").last();
 await card.getByLabel("商品规格").selectOption({index:1});
 await card.getByLabel("加入数量").fill("3");
 await card.getByRole("button",{name:"核对后加入",exact:true}).click();
 let writes=0;
 await page.route("**/api/shopping/cart-commands",async route=>{
  if(route.request().method()!=="POST"){await route.continue();return;}
  writes++;const r=await route.fetch();expect(r.status()).toBe(200);await route.abort("failed");
 });
 await card.getByRole("button",{name:"确认加入购物车",exact:true}).dblclick();
 await expect(card).toContainText("商城已确认");
 expect(writes).toBe(1);
 expect((await api("tools/get_cart",{})).quantity).toBe(3);
 expect(await page.locator(".bubble:not(.mine)").last().innerText()).not.toContain("还没有修改");
 await page.screenshot({path:path.join(out,"added-mobile.png")});
 const chat=(await api("chats"))[0].id;
 await page.unrouteAll();
 await page.evaluate(()=>sessionStorage.clear());
 await page.goto(origin+"/orders?chat="+chat);
 await expect(page.locator(".cart-assistance")).toContainText("商城已确认");
 report.checks.push("server receipt survives lost response and cleared browser session storage");
 const removed=await say("我又不想要了，给我移出购物车吧");
 expect(removed).toContain("已移出");
 expect((await api("tools/get_cart",{})).quantity).toBe(0);
 await expect(page.locator(".cart-assistance")).toContainText("已不在购物车中");
 expect(await say("删了吗？")).toContain("已移出");
 await page.screenshot({path:path.join(out,"removed-mobile.png")});
 expect((await api("shopping/orders")).total).toBe(0);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await page.setViewportSize({width:1440,height:1000});await page.reload();
 await expect(page.locator(".cart-assistance")).toContainText("已不在购物车中");
 await page.screenshot({path:path.join(out,"restored-desktop.png")});
 expect(errors).toEqual([]);
 report.checks.push("broad shopping has actual inventory candidates","Chinese budget then category","one confirmed write on double click","chat removal actually removes","follow-up uses merchant receipt","earlier add card updates after removal","mobile no page overflow","desktop refresh restores","no order or payment created");
 Object.assign(report,{status:"passed",chat,cart_writes:writes,errors});
 writeFileSync(path.join(out,"trace.json"),JSON.stringify(await api("chats/"+chat+"/events"),null,2));
}catch(e){report.status="failed";report.error=String(e);await page.screenshot({path:path.join(out,"failure.png")});throw e;}
finally{writeFileSync(path.join(out,"result.json"),JSON.stringify(report,null,2));await browser.close();}

