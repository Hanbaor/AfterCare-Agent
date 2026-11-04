import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";
const root = process.cwd();
const require = createRequire(path.join(root, "apps/web/package.json"));
const { chromium, expect } = require("@playwright/test");
const creds = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const { order, item } = JSON.parse(process.env.QA_ORDER);
const out = path.join(root, ".runtime/live-chat");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 1280, height: 860 },
  locale: "zh-CN",
  recordVideo: { dir: out, size: { width: 1280, height: 860 } },
});
const page = await ctx.newPage();
page.setDefaultTimeout(160000);
try {
  await page.goto("http://localhost:8780/orders");
  await page.getByLabel("账号", { exact: true }).fill("demo6");
  await page.getByLabel("密码", { exact: true }).fill(creds.demo6);
  await page.getByRole("button", { name: "登录", exact: true }).click();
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
    .filter({ has: page.getByText("售后助手", { exact: true }) })
    .first();
  await Promise.race([
    link.waitFor({ state: "visible" }),
    firstReply.waitFor({ state: "visible" }),
  ]);
  if (!(await link.isVisible())) {
    await page
      .getByPlaceholder("描述商品、订单或遇到的问题")
      .fill(
        "是质量问题（QUALITY），右侧无声，换过音源仍然如此。选择上述订单的蓝色款，整项退回。请生成可核对的方案。",
      );
    await send.click();
  }
  await link.waitFor({ state: "visible" });
  await page.screenshot({ path: path.join(out, "chat-proposal.png") });
  await page.getByRole("link", { name: "打开确认页" }).first().click();
  await expect(page.getByText("¥147.00", { exact: true })).toBeVisible();
  await expect(page.getByText(order, { exact: true })).toBeVisible();
  const action = new URL(page.url()).pathname.split("/").pop();
  await page.screenshot({ path: path.join(out, "verified.png") });
  await page.getByRole("button", { name: "确认提交退货申请" }).click();
  await expect(page.getByText(/批准已保存/)).toBeVisible();
  await page.getByRole("link", { name: "返回客服对话", exact: false }).click();
  await page
    .getByText(/退货申请已登记。申请编号/)
    .last()
    .waitFor({ state: "visible" });
  const reply = await page
    .getByText(/退货申请已登记。申请编号/)
    .last()
    .innerText();
  await page.screenshot({
    path: path.join(out, "real-agent-receipt.png"),
    fullPage: true,
  });
  console.log(
    JSON.stringify({
      model: "Qwen/Qwen3-8B",
      order,
      item,
      action,
      reply,
      origin: "WSL Chromium / localhost:8780",
    }),
  );
} finally {
  await ctx.close();
  await page.video().saveAs(path.join(out, "natural-language.webm"));
  await browser.close();
}
