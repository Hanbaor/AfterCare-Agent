import { createRequire } from "node:module";
import { readFileSync, mkdirSync } from "node:fs";
import path from "node:path";
const root = process.cwd();
const require = createRequire(path.join(root, "apps/web/package.json"));
const { chromium, expect } = require("@playwright/test");
const creds = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const { order, item } = JSON.parse(process.env.QA_ORDER);
const origin = "http://localhost:8780";
const out =
  process.env.AFTERCARE_BROWSER_ARTIFACTS ??
  path.join(root, ".runtime/storefront-application");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 1280, height: 860 },
  locale: "zh-CN",
  recordVideo: { dir: out, size: { width: 1280, height: 860 } },
});
let page;
try {
  // Establish the session before opening the recorded browser page.
  const login = await ctx.request.post(origin + "/api/login", {
    headers: { Origin: origin },
    data: { name: "demo6", password: creds.demo6, shop: "mall" },
  });
  expect(login.ok()).toBeTruthy();
  page = await ctx.newPage();
  page.setDefaultTimeout(160000);
  await page.goto(origin + "/orders");
  await page.getByLabel("查找订单").fill("QA" + order);
  await page.getByRole("button", { name: "查询", exact: true }).click();
  await page
    .locator(".purchase-line")
    .filter({ hasText: "QA-BLUE" })
    .getByRole("button", { name: "问这件商品" })
    .click();
  const prompt = "这副耳机右边没声音，换过音源也一样。请帮我办理整项退货。";
  const send = page.getByRole("button", { name: "发送", exact: true });
  await page.getByPlaceholder("描述商品、订单或遇到的问题").fill(prompt);
  await send.click();
  const link = page.getByRole("link", { name: "打开确认页" }).first();
  const firstReply = page
    .locator(".bubble")
    .filter({ has: page.getByText("商城客服", { exact: true }) })
    .first();
  await Promise.race([
    link.waitFor({ state: "visible" }),
    firstReply.waitFor({ state: "visible" }),
  ]);
  if (!(await link.isVisible())) {
    await page
      .getByPlaceholder("描述商品、订单或遇到的问题")
      .fill(
        "是的，这一项一起退。原因就是右侧没声音，麻烦把退货方案发给我。",
      );
    await send.click();
  }
  await link.waitFor({ state: "visible" });
  await page.screenshot({ path: path.join(out, "chat-proposal.png") });
  await page.waitForTimeout(1600); // Give the recorded proposal time to be read.
  await page.getByRole("link", { name: "打开确认页" }).first().click();
  await expect(page.locator(".care-details")).toContainText("¥147.00");
  const action = new URL(page.url()).pathname.split("/").pop();
  await page.screenshot({ path: path.join(out, "verified.png") });
  await page.waitForTimeout(1600);
  await page.getByRole("button", { name: "确认并提交申请" }).click();
  await expect(
    page.getByRole("heading", { name: "售后申请已登记" }),
  ).toBeVisible({ timeout: 45000 });
  await page.screenshot({ path: path.join(out, "confirmation-receipt.png") });
  await page.waitForTimeout(1600);
  await page.getByRole("link", { name: "返回客服对话", exact: false }).click();
  const settled = page
    .locator(".bubble:not(.mine)")
    .filter({ hasText: /退货申请已登记。申请编号|待商家审核/ })
    .last();
  await settled.waitFor({ state: "visible" });
  const reply = await settled.locator(".chat-answer").innerText();
  await page.screenshot({
    path: path.join(out, "real-agent-receipt.png"),
    fullPage: true,
  });
  await page.waitForTimeout(1600);
  console.log(
    JSON.stringify({
      order,
      item,
      action,
      reply,
      origin: "WSL Chromium / localhost:8780",
    }),
  );
} finally {
  const video = page?.video();
  await ctx.close();
  if (video) await video.saveAs(path.join(out, "natural-language.webm"));
  await browser.close();
}
