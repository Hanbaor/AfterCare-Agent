import {chromium,expect} from "@playwright/test";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const origin="http://localhost:8780",root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/session-isolation");
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:1366,height:900},locale:"zh-CN"});
const orders=await context.newPage(),control=await context.newPage(),delayed=await context.newPage(),errors=[];
for(const p of [orders,control,delayed]) { p.setDefaultTimeout(20000); p.on("pageerror",e=>errors.push(e.message)); }
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf,"X-AfterCare-Context":me.context_tag,Origin:origin},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const a=await api("me");
 await api("shopping/cart",{sku:"AC-SKU-01",quantity:1,previous:0});
 const preview=await api("shopping/preview?sku=AC-SKU-02&quantity=1");
 const receipt=await api("shopping/buy-now",{operation:crypto.randomUUID(),version:preview.version,sku:"AC-SKU-02",quantity:1});
 await orders.goto(origin+"/orders");
 await expect(orders.locator(".purchase")).toHaveCount(1);
 await orders.locator(".floating-help").click();
 await expect(orders.getByRole("dialog")).toBeVisible();
 await orders.locator(".compose textarea").fill("这是账号 A 尚未发送的私人草稿");
 let release;
 const gate=new Promise(resolve=>release=resolve);
 let caught;const received=new Promise(resolve=>caught=resolve);
 await delayed.route("**/api/shopping/cart",async route=>{
   if(route.request().headers()["x-aftercare-context"]!==a.context_tag){await route.continue();return;}
   const response=await route.fetch();caught();await gate;
   await route.fulfill({response});
 });
 await delayed.goto(origin+"/bag");
 await received;
 await control.goto(origin+"/account");
 await control.getByRole("button",{name:"退出登录",exact:true}).click();
 await expect(orders.getByRole("dialog")).toHaveCount(0);
 await expect(orders.getByRole("heading",{name:"登录账号",exact:true})).toBeVisible();
 await control.goto(origin+"/orders");
 await control.getByRole("button",{name:"一键体验商城 →",exact:true}).click();
 await expect(control.getByRole("heading",{name:"登录账号",exact:true})).toHaveCount(0);
 const b=await api("me");
 expect(a.owner).not.toBe(b.owner);
 await expect(orders.locator(".purchase")).toHaveCount(0);
 await expect(orders.getByRole("heading",{name:"登录账号",exact:true})).toHaveCount(0);
 release();
 await expect(delayed.locator(".bag-line")).toHaveCount(0);
 await expect(delayed.getByText("购物车还是空的", {exact:true})).toBeVisible();
 await delayed.unrouteAll();
 expect((await api("shopping/orders")).total).toBe(0);
 expect((await api("shopping/cart")).lines).toEqual([]);
 await orders.locator(".floating-help").click();
 await expect(orders.locator(".compose textarea")).toHaveValue("");
 await orders.screenshot({path:path.join(out,"switched-empty-chat.png"),fullPage:true});
 // No storage broadcast: a cookie change outside the UI must still be detected on focus.
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 await orders.evaluate(()=>window.dispatchEvent(new Event("focus")));
 await expect(orders.getByRole("dialog")).toHaveCount(0);
 // Stale same-origin API callers get a context conflict before touching the current account.
 const stale=await context.request.get(origin+"/api/shopping/orders",{headers:{"X-AfterCare-Context":b.context_tag}});
 expect(stale.status()).toBe(409);
 await context.clearCookies();
 await orders.evaluate(()=>window.dispatchEvent(new Event("focus")));
 await expect(orders.getByRole("heading",{name:"登录账号",exact:true})).toBeVisible();
 expect(errors).toEqual([]);
 const result={status:"passed",model_calls:0,original_order:receipt.order_ref,checks:["cross-tab logout clears private page and drawer","cross-tab login remounts account-scoped UI","late previous-owner response ignored","new owner cart and orders stay empty","draft text does not cross accounts","focus detects silent cookie rotation","stale context rejected before read/write","expired login clears private UI","zero browser errors"]};
 writeFileSync(path.join(out,"result.json"),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{await browser.close();}
