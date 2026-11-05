// Scripted renderer fixture. This does not test or call a language model.
import {chromium,expect} from "@playwright/test";
import {execFileSync} from "node:child_process";
import {mkdirSync,writeFileSync} from "node:fs";
import path from "node:path";
const root=path.resolve(import.meta.dirname,"../../.."),out=path.join(root,"artifacts/chat-formatting"),origin="http://localhost:8780";
mkdirSync(out,{recursive:true});
const browser=await chromium.launch(),context=await browser.newContext({viewport:{width:390,height:844},locale:"zh-CN"}),page=await context.newPage();
page.setDefaultTimeout(20000);
const requests=[];page.on("request",r=>requests.push(r.url()));
try{
 await context.request.post(origin+"/api/shopping/experience",{headers:{Origin:origin},data:{}});
 const me=await(await context.request.get(origin+"/api/me")).json();
 const prose="**退货条件**\n\n1. 核对已收货商品。\n2. 提交申请后等待商家审核。\n\n[外部入口](https://example.invalid/phish)\n\n![tracking](https://example.invalid/pixel)\n\n<script>window.untrustedScript=true</script>\n\n<img src=x onerror=window.untrustedScript=true>"+"\n\n请以实际订单状态和商家审核结果为准。".repeat(20);
 const script="import sys;from aftercare.db import db,scope,emit;s=scope(sys.argv[1],'mall')\nwith db() as c:\n r=c.execute(\"INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(gen_random_uuid(),%s,'mall','QA Markdown renderer',true) RETURNING id\",(s.owner,)).fetchone()['id'];emit(c,s,'assistant',{'message':sys.argv[2]},r);print(r)";
 const chat=execFileSync("uv",["run","--locked","python","-c",script,me.owner,prose],{cwd:root,encoding:"utf8"}).trim();
 await page.goto(origin+"/orders?chat="+chat);
 await expect(page.locator(".chat-answer strong")).toHaveText("退货条件");
 await expect(page.locator(".chat-answer ol li")).toHaveCount(2);
 await expect(page.locator(".chat-answer a,.chat-answer img,.chat-answer script")).toHaveCount(0);
 expect(await page.evaluate(()=>window.untrustedScript)).toBeUndefined();
 expect(requests.some(x=>x.includes("example.invalid"))).toBeFalsy();
 await expect.poll(()=>page.locator(".chat-feed").evaluate(el=>el.scrollHeight-el.scrollTop-el.clientHeight)).toBeLessThan(3);
 await page.locator(".chat-feed").evaluate(el=>{el.scrollTop=0;});
 await expect.poll(()=>page.locator(".chat-feed").evaluate(el=>el.scrollTop)).toBe(0);
 await page.screenshot({path:path.join(out,"safe-formatting.png"),fullPage:true});
 const follow="import sys;from aftercare.db import db,scope,emit;s=scope(sys.argv[1],'mall')\nwith db() as c: emit(c,s,'assistant',{'message':'新增回复：你的阅读位置应保持不变。'},sys.argv[2])";
 execFileSync("uv",["run","--locked","python","-c",follow,me.owner,chat],{cwd:root});
 await expect(page.locator(".chat-answer")).toHaveCount(2);
 expect(await page.locator(".chat-feed").evaluate(el=>el.scrollTop)).toBeLessThan(5);
 await page.getByRole("button",{name:"回到最新消息 ↓",exact:true}).click();
 await expect.poll(()=>page.locator(".chat-feed").evaluate(el=>el.scrollHeight-el.scrollTop-el.clientHeight)).toBeLessThan(3);
 const result={status:"passed",model_calls:0,fixture:"scripted persisted assistant message",checks:["bold and lists rendered","no raw HTML execution","no model-generated image fetch","model-generated navigation rendered as text","async content scrolls to latest","new reply preserves customer reading position","explicit return-to-latest works"]};
 writeFileSync(path.join(out,"result.json"),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{await browser.close();}
