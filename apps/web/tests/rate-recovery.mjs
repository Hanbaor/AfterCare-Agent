import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/rate-incident"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN",timezoneId:"Asia/Singapore"}),page=await context.newPage();
page.setDefaultTimeout(25000);
const errors=[];page.on("pageerror",e=>errors.push(e.message));
async function api(url,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+url):await context.request.post(origin+"/api/"+url,{headers:{"X-CSRF":me.csrf,Origin:origin},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
const report={status:"running",entry:"real worker + MCP + mall, no model",cooldown_ui:"scripted historical failure and simulated status response, not a real 429"};
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const me=await api("me"),preview=await api("shopping/preview?sku=AC-SKU-01&quantity=1");
 const order=await api("shopping/buy-now",{operation:crypto.randomUUID(),version:preview.version,sku:"AC-SKU-01",quantity:1});
 await api("shopping/pickup/"+order.order_ref,{});
 await page.goto(origin+"/");
 await page.locator(".floating-help").click();
 await page.getByLabel("咨询内容").fill("我想退个航母");
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toContainText("没有找到匹配的本人订单");
 await page.getByLabel("咨询内容").fill("我想退货");
 await page.getByRole("button",{name:"发送",exact:true}).click();
 await expect(page.locator(".bubble:not(.mine)")).toHaveCount(2);
 await expect(page.locator(".bubble:not(.mine)").last()).toContainText("选择订单");
 const chat=(await api("chats"))[0].id,events=await api("chats/"+chat+"/events");
 expect(events.filter(e=>e.kind==="failure")).toHaveLength(0);
 await page.screenshot({path:path.join(out,"original-messages-fixed.png"),fullPage:true});
 const countScript="import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
 const calls=Number(execFileSync("uv",["run","--locked","python","-c",countScript,chat],{cwd:root,encoding:"utf8"}).trim());
 expect(calls).toBe(0);
 // Persist a clearly named renderer fixture; do not set/reset the real project cooldown.
 const fixture="import sys,json;from aftercare.db import db,scope,emit;s=scope(sys.argv[1],'mall')\nwith db() as c:\n r=c.execute(\"INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(gen_random_uuid(),%s,'mall','QA simulated rate failure',true) RETURNING id\",(s.owner,)).fetchone()['id'];emit(c,s,'failure',{'code':'MODEL_RATE_LIMIT','source':'provider','retry_at':sys.argv[2]},r);emit(c,s,'assistant',{'status':'FAILED','message':'智能回复受模型服务限流影响。可以选择订单继续。'},r);print(r)";
 const until=new Date(Date.now()+80000).toISOString();
 const fixtureChat=execFileSync("uv",["run","--locked","python","-c",fixture,me.owner,until],{cwd:root,encoding:"utf8"}).trim();
 await page.route("**/api/model-status",route=>route.fulfill({json:{state:"COOLDOWN",retry_at:until}}));
 await page.goto(origin+"/orders?chat="+fixtureChat);
 await expect(page.locator(".model-recovery")).toContainText("秒后");
 await page.screenshot({path:path.join(out,"cooldown-actions.png"),fullPage:true});
 await page.getByRole("button",{name:"选择订单继续",exact:true}).click();
 await page.locator(".picker-product").click();
 await page.getByRole("button",{name:"申请整项退货",exact:true}).click();
 await page.getByLabel("退货原因类型").selectOption("UNWANTED");
 await page.getByLabel("原因说明").fill("买重复了，不再需要。");
 await page.getByRole("button",{name:/生成|准备/}).click();
 await expect(page.getByRole("link",{name:"打开确认页 →",exact:true})).toBeVisible({timeout:30000});
 await page.getByRole("link",{name:"打开确认页 →",exact:true}).click();
 await page.getByRole("button",{name:"确认并提交申请",exact:true}).click();
 await expect(page.getByRole("heading",{name:"售后申请已登记",exact:true})).toBeVisible({timeout:30000});
 const sale=await api("tools/list_after_sales",{order_ref:order.order_ref});
 expect(sale.applications).toHaveLength(1);
 const allChats=await api("chats");
 const allCalls=allChats.map(c=>Number(execFileSync("uv",["run","--locked","python","-c",countScript,c.id],{cwd:root,encoding:"utf8"}).trim()));
 expect(allCalls.every(n=>n===0)).toBeTruthy();
 expect(errors).toEqual([]);
 Object.assign(report,{status:"passed",model_calls:0,chat,application:sale.applications[0].application_ref,checks:["original two messages handled","unknown product searched in actual owned orders","explicit order selection","cooldown time and actionable controls","confirmed form submits one real application without a model","zero browser errors"]});
 writeFileSync(path.join(out,"entry-trace.json"),JSON.stringify(events,null,2));
 console.log(JSON.stringify(report));
}catch(e){report.status="failed";report.error=String(e);await page.screenshot({path:path.join(out,"browser-failure.png"),fullPage:true});throw e;}
finally{writeFileSync(path.join(out,"browser-result.json"),JSON.stringify(report,null,2));await browser.close();}

