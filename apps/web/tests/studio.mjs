import { chromium, expect } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../../.."),
  dir = path.join(root, "artifacts/screens/studio");
mkdirSync(dir, { recursive: true });
const browser = await chromium.launch(),
  page = await browser.newPage({
    viewport: { width: 1440, height: 980 },
    locale: "zh-CN",
    reducedMotion: "reduce",
  });
const origin = "http://localhost:8780",
  errors = [];
page.on("pageerror", (e) => errors.push(e.message));
try {
  await page.goto(origin);
  await expect(page.getByRole("heading", { name: "无线耳机." })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: path.join(dir, "home.png") });
  await page.getByRole("button", { name: "材质近景", exact: true }).click();
  await expect(page.getByRole("heading", { name: "近看细节." })).toBeVisible();
  await page.screenshot({ path: path.join(dir, "material.png") });
  await page
    .getByRole("link", { name: "查看商品", exact: false })
    .first()
    .click();
  await page.getByRole("button", { name: "材质近景", exact: true }).click();
  await expect(
    page.getByRole("img", { name: "无线耳机材质近景" }),
  ).toBeVisible();
  await page.screenshot({ path: path.join(dir, "product.png") });
  await page.getByRole("button", { name: "AC-SKU-01", exact: true }).click();
  await page
    .locator(".product-actions")
    .getByRole("button", { name: "联系客服" })
    .click();
  const help = page.getByRole("dialog", { name: "商品咨询" });
  await help.getByRole("button", { name: "当前规格多少钱？" }).click();
  await expect(help.locator(".bubble").last()).toContainText("¥51.00");
  await page.screenshot({ path: path.join(dir, "guide.png") });
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(origin);
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("mobile overflow");
  await page.screenshot({ path: path.join(dir, "mobile.png") });
  await page.setViewportSize({ width: 1366, height: 900 });
  const archived = JSON.parse(
    readFileSync(path.join(root, "artifacts/storefront-traces.json"), "utf8"),
  ).application;
  const creds = JSON.parse(
    readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
  );
  await page.goto(origin + "/orders?chat=" + archived.chat);
  await page.getByLabel("账号", { exact: true }).fill("demo6");
  await page.getByLabel("密码", { exact: true }).fill(creds.demo6);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  const chat = page.getByRole("dialog", { name: "在线客服" });
  await expect(
    chat.getByText(new RegExp("申请编号 " + archived.receipt.application_ref)),
  ).toBeVisible();
  await page.screenshot({ path: path.join(dir, "support.png") });
  if (errors.length) throw Error(errors.join("\n"));
  console.log(
    "passed: desktop and phone, product stage and gallery, prelogin price, signed member chat replay; browser " +
      browser.version(),
  );
} finally {
  await browser.close();
}
