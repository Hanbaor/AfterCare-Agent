import { chromium, expect } from "@playwright/test";
import { readFileSync, mkdirSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../..");
const credentials = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const out = path.join(root, "artifacts/screens");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ headless: true });
const ctx = await browser.newContext({
  viewport: { width: 1300, height: 900 },
  locale: "zh-CN",
  recordVideo: {
    dir: path.join(root, ".runtime/videos"),
    size: { width: 1300, height: 900 },
  },
});
const page = await ctx.newPage();
const origin = "http://localhost:8780";
const { order, item } = JSON.parse(process.env.QA_ORDER);
async function login(name) {
  await page.goto(origin);
  await page.getByLabel("账号", { exact: true }).fill(name);
  await page.getByLabel("密码", { exact: true }).fill(credentials[name]);
  await page.getByRole("button", { name: "登录", exact: true }).click();
}
try {
  await page.goto(origin);
  await expect(page.getByRole("heading", { name: "登录工作区" })).toBeVisible();
  await page.screenshot({ path: path.join(out, "01-login.png") });
  await login("demo6");
  await page.getByPlaceholder("输入商品名称或订单号").fill("QA" + order);
  await page.getByRole("button", { name: "查询", exact: true }).click();
  await page.getByRole("button", { name: new RegExp("QA" + order) }).click();
  await page.getByRole("button", { name: /验收耳机/ }).click();
  await expect(page.getByText("符合整项退货条件")).toBeVisible();
  await page.getByLabel("退货原因").fill("耳机右侧无声，已更换音源");
  await page.getByRole("button", { name: "生成申请方案" }).click();
  await expect(
    page.getByRole("link", { name: "前往本人确认页" }),
  ).toBeVisible();
  await page.screenshot({
    path: path.join(out, "02-workspace.png"),
    fullPage: true,
  });
  await page.getByRole("link", { name: "前往本人确认页" }).click();
  await expect(page.getByText("¥147.00", { exact: true })).toBeVisible();
  await page.screenshot({
    path: path.join(out, "03-confirmation.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "确认提交退货申请" }).click();
  await expect(page.getByText(/批准已保存/)).toBeVisible();
  await page
    .getByRole("link", { name: "返回售后工作区", exact: false })
    .click();
  await page.getByRole("button", { name: "我的售后", exact: true }).click();
  const action = page
    .locator("article")
    .filter({ has: page.getByRole("button", { name: "提交已批准申请" }) })
    .filter({ hasText: order })
    .last();
  await action.getByRole("button", { name: "提交已批准申请" }).click();
  await expect(page.getByText("申请已登记", { exact: true })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "我的售后", exact: true }).click();
  await expect(
    page.getByRole("button", { name: /验收耳机.*待商家审核/ }).first(),
  ).toBeVisible();
  await page.screenshot({
    path: path.join(out, "04-receipt.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "退出" }).click();
  await login("operator");
  await page.getByRole("button", { name: "任务记录" }).click();
  await expect(
    page.getByRole("heading", { name: "运行与人工工单" }),
  ).toBeVisible();
  await page.screenshot({ path: path.join(out, "05-console.png") });
  console.log(
    JSON.stringify({
      browser: browser.version(),
      order,
      item,
      workflow:
        "login, order selection, eligibility, proposal, approval, submission, reload, operator console",
    }),
  );
} finally {
  await ctx.close();
  await page
    .video()
    .saveAs(path.join(root, ".runtime/videos/customer-demo.webm"));
  await browser.close();
}
