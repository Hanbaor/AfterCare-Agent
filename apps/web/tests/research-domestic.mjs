import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const out=path.resolve(import.meta.dirname,"../../../.runtime/domestic-research");
mkdirSync(out,{recursive:true});
const browser=await chromium.launch();
const sources=[
 ["jd","https://help.jd.com/user/issue/167-265.html"],
 ["pdd","https://www.yangkeduo.com/home/help/"],
 ["mi","https://www.mi.com/service"],
 ["tmall","https://www.tmall.com/wow/chaoshi/act/help-shouhoufuwu"]
];
const results=[];
for(const [key,url] of sources) {
 const page=await browser.newPage({viewport:{width:1440,height:1000},locale:"zh-CN"});
 try {
  const response=await page.goto(url,{waitUntil:"domcontentloaded",timeout:30000});
  if(key==="pdd") {
   await page.getByText("退换货流程",{exact:false}).first().click({timeout:5000}).catch(()=>{});
  }
  await page.screenshot({path:path.join(out,key+".png"),fullPage:true});
  results.push({key,url,final:page.url(),status:response?.status(),title:await page.title(),images:await page.locator("img").evaluateAll(imgs=>imgs.map(i=>({src:i.src,alt:i.alt})).filter(i=>i.src).slice(-20))});
 }catch(e){results.push({key,url,error:String(e).slice(0,220)});}
 await page.close();
}
await browser.close();
writeFileSync(path.join(out,"sources.json"),JSON.stringify(results,null,2));
console.log(results.map(({key,status,title,error})=>({key,status,title,error})));
