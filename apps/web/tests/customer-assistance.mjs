import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync,readFileSync} from "node:fs";
import path from "node:path";
const origin="http://localhost:8780",root=path.resolve(import.meta.dirname,"../../.."),out=process.env.AFTERCARE_BROWSER_ARTIFACTS||path.join(root,"artifacts/customer-assistance");
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN",timezoneId:"Asia/Singapore"});
const page=await context.newPage();page.setDefaultTimeout(30000);
const errors=[];page.on("pageerror",e=>errors.push(e.message));
const report={status:"running",backend:"actual mall + Java + MCP + PostgreSQL",model:"deterministic explicit UI and service intents",fault:"browser loses an actual committed cart response"};
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
async function send(text){
 const n=await page.locator(".bubble:not(.mine)").count();
 await page.getByLabel("咨询内容").fill(text);
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(n+1,{timeout:45000});
 return page.locator(".bubble:not(.mine)").last().innerText();
}
async function shot(name){await page.screenshot({path:path.join(out,name+".png"),fullPage:false});}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 await page.goto(origin+"/");
 await page.locator(".floating-help").click();
 await page.getByRole("button",{name:"查看全部客服服务 →",exact:true}).click();
 await expect(page.locator(".service-options button")).toHaveCount(9,{timeout:45000});
 await page.locator(".service-options").scrollIntoViewIfNeeded();await shot("service-menu-mobile");
 await send("推荐50元以内的鼠标");
 const cards=page.locator(".catalog-chat-results").last();
 await cards.getByRole("checkbox").nth(0).check();await cards.getByRole("checkbox").nth(1).check();
 await cards.getByRole("button",{name:"对比所选（2）",exact:true}).click();
 await expect(page.locator(".compare-card")).toHaveCount(1);
 await expect(page.locator(".compare-card table thead th")).toHaveCount(3);
 expect(await page.locator(".compare-scroll").evaluate(el=>el.scrollWidth<=el.clientWidth)).toBeTruthy();
 await page.locator(".compare-card").scrollIntoViewIfNeeded();await shot("comparison-mobile");
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await cards.getByRole("button",{name:"加入购物车",exact:true}).first().click();
 const cartCard=page.locator(".cart-assistance").last();
 await expect(cartCard).toBeVisible();
 expect((await api("tools/get_cart",{})).lines).toEqual([]);
 await cartCard.getByLabel("商品规格").selectOption({index:1});
 await cartCard.getByLabel("加入数量").fill("2");
 await cartCard.getByRole("button",{name:"核对后加入",exact:true}).click();
 await expect(cartCard).toContainText("加入后共 2 件");
 expect((await api("tools/get_cart",{})).lines).toEqual([]);
 await cartCard.scrollIntoViewIfNeeded();await shot("cart-confirm-mobile");
 let writes=0;
 await page.route("**/api/shopping/cart-commands",async route=>{
   if(route.request().method()!=="POST"){await route.continue();return;}
   writes++;const r=await route.fetch();expect(r.status()).toBe(200);await route.abort("failed");
 });
 await cartCard.getByRole("button",{name:"确认加入购物车",exact:true}).dblclick();
 await expect(cartCard).toContainText("本次核对该规格为 2 件");
 await expect(cartCard.locator("[role=alert]")).toHaveCount(0);
 expect(writes).toBe(1);
 let cart=await api("tools/get_cart",{});expect(cart.quantity).toBe(2);
 expect((await api("shopping/orders")).total).toBe(0);
 const chat=(await api("chats"))[0].id;
 await page.goto(origin+"/orders?chat="+chat);await page.reload();
 await expect(page.locator(".cart-assistance")).toContainText("商城已确认");
 expect((await api("tools/get_cart",{})).quantity).toBe(2);
 await page.unrouteAll();
 const summary=await send("购物车里有什么，一共多少钱？");
 expect(summary).toContain("共 2 件");
 await expect(page.locator(".assistance-card")).toContainText((cart.total_cents/100).toFixed(2));
 const feedback=page.locator(".bubble:not(.mine)").last().locator(".response-feedback");
 await feedback.getByRole("button",{name:"没解决",exact:true}).click();
 await feedback.getByLabel("反馈原因").fill("QA 希望补充更清楚的规格差异");
 await feedback.getByRole("button",{name:"保存原因",exact:true}).click();
 await expect.poll(async()=> (await api("chats/"+chat+"/feedback")).filter(f=>f.comment==="QA 希望补充更清楚的规格差异").length).toBe(1);
 await page.reload();
 await expect(page.locator(".response-feedback button[aria-pressed=true]")).toContainText("没解决");
 const staff=await browser.newContext({viewport:{width:1366,height:900},locale:"zh-CN"});
 const accounts=JSON.parse(readFileSync(path.join(root,".runtime/accounts.json"),"utf8"));
 await staff.request.post(origin+"/api/login",{data:{name:"operator",password:accounts.operator,shop:"mall"}});
 const consolePage=await staff.newPage();await consolePage.goto(origin+"/console");
 await consolePage.getByRole("button",{name:"顾客反馈",exact:true}).click();
 await expect(consolePage.locator(".quality-console")).toContainText("QA 希望补充更清楚的规格差异");
 await consolePage.screenshot({path:path.join(out,"operator-feedback.png"),fullPage:false});
 await staff.close();
 const created=await send("帮我登记发票咨询，请先核对抬头");
 expect(created).toContain("已登记");
 const updated=await send("补充：请先确认抬头再开票");
 expect(updated).toContain("原服务单");
 const events=await api("chats/"+chat+"/events");
 const ticket=events.filter(e=>e.kind==="tool"&&e.body.name==="append_service_message").at(-1).body.result.data;
 expect(ticket.messages.filter(m=>m.body==="请先确认抬头再开票")).toHaveLength(1);
 await page.locator(".action-bubble").last().scrollIntoViewIfNeeded();await shot("ticket-followup-mobile");
 // Explicitly create a separate simulated order for status verification, after proving add-to-cart placed none.
 cart=await api("tools/get_cart",{});
 const purchase=await api("shopping/checkout",{version:cart.version,operation:crypto.randomUUID()});
 const status=await send("查询订单 "+purchase.order_sn+" 的物流状态");
 expect(status).toContain("待自提");expect(status).toContain("无快递轨迹");
 await page.locator(".assistance-card").last().scrollIntoViewIfNeeded();await shot("order-status-mobile");
 expect((await api("shopping/orders?state=pickup")).total).toBe(1);
 expect((await api("chats/"+chat+"/events")).filter(e=>e.kind==="failure")).toHaveLength(0);
 const countScript="import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
 const modelCalls=Number(execFileSync("uv",["run","--locked","python","-c",countScript,chat],{cwd:root,encoding:"utf8"}).trim());
 expect(modelCalls).toBe(0);expect(errors).toEqual([]);
 Object.assign(report,{status:"passed",chat,cart_writes:writes,model_calls:modelCalls,order:purchase.order_ref,ticket:ticket.ticket_ref,checks:["capability menu","typed product comparison","explicit SKU quantity confirmation","no cart mutation before confirmation","response loss and refresh cause no duplicate addition","live cart quantity and total","feedback persists across refresh and reaches operator","same service ticket receives exact supplement","real pickup status without invented tracking","zero browser errors"]});
 writeFileSync(path.join(out,"trace.json"),JSON.stringify(await api("chats/"+chat+"/events"),null,2));
 console.log(JSON.stringify(report));
}catch(e){report.status="failed";report.error=String(e);await shot("failure");throw e;}
finally{writeFileSync(path.join(out,"browser-result.json"),JSON.stringify(report,null,2));await browser.close();}

