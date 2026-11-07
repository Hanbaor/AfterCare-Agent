import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/policy-scope/browser"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"});
const page=await context.newPage();page.setDefaultTimeout(30000);
const report={status:"running",model:"not called; actual merchant and trusted customer UI",checks:[]};
const errors=[];page.on("pageerror",e=>errors.push(e.message));
async function api(name,body){
 const me=await(await context.request.get(origin+"/api/me")).json();
 const r=body===undefined?await context.request.get(origin+"/api/"+name):await context.request.post(origin+"/api/"+name,{headers:{"X-CSRF":me.csrf},data:body});
 expect(r.ok()).toBeTruthy();return r.json();
}
try {
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const preview=await api("shopping/preview?sku=AC-SKU-18&quantity=1");
 const order=await api("shopping/buy-now",{operation:crypto.randomUUID(),version:preview.version,sku:"AC-SKU-18",quantity:1});
 await api("shopping/pickup/"+order.order_ref,{});
 const item=(await api("tools/get_order",{order_ref:order.order_ref})).items[0].order_item_ref;
 const draft=await api("tools/prepare_return_application",{order_item_ref:item,reason_code:"QUALITY",reason:"QA 按键失灵，需要核对政策"});
 await page.goto(origin+"/confirm/"+draft.action_ref);
 await page.getByText("查看适用规则与申请版本",{exact:true}).click();
 await expect(page.locator(".policy-scope").filter({hasText:"数码配件"})).toHaveCount(1);
 await expect(page.locator(".care-policy")).toContainText("demo-v2");
 await expect(page.locator(".care-policy")).toContainText("本次核验日期");
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await page.locator(".policy-scope").last().scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,"mobile-policy.png")});
 const mutate="import sys\nfrom aftercare.dataset import connect\nwith connect() as c,c.cursor() as q:\n q.execute('UPDATE oms_order_item SET product_id=83003 WHERE id=%s AND order_id=%s',(sys.argv[1],sys.argv[2]));assert q.rowcount==1;c.commit()";
 execFileSync("uv",["run","--locked","python","-c",mutate,item,order.order_ref],{cwd:root});
 // The customer approves the old visible snapshot; fresh service validation must refuse the write.
 await page.getByRole("button",{name:/确认.*提交|确认.*申请/}).click();
 await expect(page.locator(".care-status-banner")).toContainText("本次申请未受理",{timeout:45000});
 await expect(page.locator(".care-status-banner")).toContainText("品类已变化");
 await page.reload();
 await expect(page.locator(".care-status-banner")).toContainText("品类已变化");
 expect((await api("tools/list_after_sales",{order_ref:order.order_ref})).applications).toEqual([]);
 await page.setViewportSize({width:1366,height:900});
 await page.locator(".care-status-banner").scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,"rejected-desktop.png")});
 expect(errors).toEqual([]);
 const state=await api("tools/get_action",{action_ref:draft.action_ref});
 Object.assign(report,{status:"passed",action:draft.action_ref,order:order.order_ref,error:state.last_error,errors,
 checks:["real v2 sources and product category","merchant date displayed","mobile wrapping without page overflow","changed merchant category refuses first write","specific rejection reason persists after refresh","no return application created"]});
} catch(e){report.status="failed";report.failure=String(e);await page.screenshot({path:path.join(out,"failure.png")});throw e;}
finally{writeFileSync(path.join(out,"result.json"),JSON.stringify(report,null,2));await browser.close();}

