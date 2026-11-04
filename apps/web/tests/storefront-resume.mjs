import { chromium, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";

const origin = "http://localhost:8780";
const root = path.resolve(import.meta.dirname, "../../..");
const accounts = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const [chat, receipt] = process.argv.slice(2);
if (!chat || !receipt)
  throw Error(
    "Usage: storefront-resume.mjs <demo6 chat UUID> <application number>",
  );
const browser = await chromium.launch();
try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 860 },
    locale: "zh-CN",
  });
  await page.goto(origin + "/orders?chat=" + encodeURIComponent(chat));
  await page.getByLabel("账号", { exact: true }).fill("demo6");
  await page.getByLabel("密码", { exact: true }).fill(accounts.demo6);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "在线客服" });
  await expect(
    drawer.getByText(new RegExp("申请编号 " + receipt)),
  ).toBeVisible();
  await page.reload();
  await expect(
    drawer.getByText(new RegExp("申请编号 " + receipt)),
  ).toBeVisible();
  await drawer.getByRole("button", { name: "关闭" }).click();
  await expect(page).toHaveURL(origin + "/orders");
  await page.getByRole("link", { name: /售后记录/ }).click();
  await page
    .getByRole("button")
    .filter({ hasText: "申请 " + receipt })
    .click();
  await expect(
    page.getByText(new RegExp("申请 " + receipt + ".*参考金额.*147.00")),
  ).toBeVisible();
  await page.screenshot({
    path: path.join(root, "artifacts/screens/storefront/returns.png"),
  });
  console.log(
    "passed: refreshed the original conversation, closed it on the order page and retrieved mall application " +
      receipt +
      " with the original amount",
  );
} finally {
  await browser.close();
}
