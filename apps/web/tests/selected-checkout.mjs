import { chromium,expect } from "@playwright/test";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/retail-checkout");
mkdirSync(out,{recursive:true});
const origin="http://localhost:8780", browser=await chromium.launch();
const context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:"zh-CN",timezoneId:"Asia/Singapore"});
const page=await context.newPage(),errors=[];page.on("pageerror",e=>errors.push(e.message));
const result={status:"running",real_backend:"mall / Java / MySQL",model_calls:0};
async function api(url,body){
 const me=await (await context.request.get(origin+"/api/me")).json();
 const response=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf},data:body});
 expect(response.ok()).toBeTruthy();return response.json();
}
async function shot(name){await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:path.join(out,name+".png"),fullPage:true});}
try{
 expect((await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}})).status()).toBe(200);
 await api("shopping/cart",{sku:"AC-SKU-01",quantity:2,previous:0});
 await api("shopping/cart",{sku:"AC-SKU-02",quantity:1,previous:0});
 const before=await api("shopping/cart");
 await page.goto(origin+"/products/83000");
 await page.getByRole("button",{name:"雾银灰",exact:true}).click();
 await page.getByRole("button",{name:"增加数量",exact:true}).click();
 await shot("product-mobile");
 await page.getByRole("button",{name:"立即购买",exact:false}).click();
 await expect(page).toHaveURL(/\/checkout\?/);
 await expect(page.locator(".bag-line")).toHaveCount(1);
 expect((await api("shopping/cart")).version).toBe(before.version);
 await shot("buy-now-mobile");
 let originalReceipt;
 await page.route("**/api/shopping/buy-now",async route=>{
  const response=await route.fetch();
  expect(response.status()).toBe(200);
  originalReceipt=await response.json();
  await route.abort("failed"); // Java has committed; the browser loses the response.
 });
 await page.getByRole("button",{name:"确认模拟下单",exact:true}).click();
 await expect(page).toHaveURL(/\/orders\?number=/,{timeout:30000});
 await page.unrouteAll();
 const orders=await api("shopping/orders");
 expect(orders.total).toBe(1);
 expect(orders.items[0].order_ref).toBe(originalReceipt.order_ref);
 expect(orders.items[0].items).toHaveLength(1);
 expect(orders.items[0].items[0].quantity).toBe(2);
 expect(orders.items[0].amount_cents).toBe(10200);
 expect(orders.items[0].items[0].variant_label).toBe("雾银灰");
 expect(Math.abs(Date.now()-Date.parse(orders.items[0].create_time))).toBeLessThan(60000);
 const afterBuy=await api("shopping/cart");
 expect(afterBuy.version).toBe(before.version);
 expect(afterBuy.lines.map(l=>[l.sku,l.quantity])).toEqual(before.lines.map(l=>[l.sku,l.quantity]));
 await page.getByRole("button",{name:"确认提货",exact:true}).click();
 await expect(page.locator(".purchase-top")).toContainText("已完成");
 await shot("order-mobile");

 await page.goto(origin+"/bag");
 await expect(page.locator(".bag-line")).toHaveCount(2);
 await page.getByRole("checkbox",{name:/选择无线耳机/}).uncheck();
 await expect(page.locator(".bag-summary .bag-total")).toContainText("52.00");
 await shot("selected-cart-mobile");
 await page.getByRole("button",{name:/去结算/}).click();
 await expect(page.locator(".bag-line")).toHaveCount(1);
 await expect(page.locator(".bag-line")).toContainText("保温杯");
 await page.getByRole("button",{name:"确认模拟下单",exact:true}).click();
 await expect(page).toHaveURL(/\/orders\?number=/);
 const after=await api("shopping/orders");
 expect(after.total).toBe(2);
 expect(after.items[0].amount_cents).toBe(5200);
 const left=await api("shopping/cart");
 expect(left.lines.map(l=>[l.sku,l.quantity])).toEqual([["AC-SKU-01",2]]);
 await page.setViewportSize({width:1366,height:900});
 await page.goto(origin+"/orders");
 await expect(page.locator(".purchase")).toHaveCount(2);
 await shot("orders-desktop");
 for(const url of ["/","/categories","/bag","/account","/support"]){
  await page.goto(origin+url);
  await page.waitForLoadState("networkidle");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await shot("desktop-"+(url.slice(1)||"home"));
 }
 await page.setViewportSize({width:390,height:844});
 for(const url of ["/","/categories","/bag","/account","/support"]){
  await page.goto(origin+url);
  await page.waitForLoadState("networkidle");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await shot("mobile-"+(url.slice(1)||"home"));
 }
 expect(errors).toEqual([]);
 Object.assign(result,{status:"passed",first_order:originalReceipt,order_count:2,remaining_cart:left.lines.map(l=>({sku:l.sku,quantity:l.quantity})),checks:["buy-now leaves existing cart untouched","buy-now only purchases requested quantity","lost Java response recovered by original operation","exactly one first order","real-time order timestamp","immutable variant snapshot","selected cart checkout preserves unselected line","desktop/mobile across storefront and service pages","zero browser errors"]});
 writeFileSync(path.join(out,"result.json"),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{await browser.close();}
