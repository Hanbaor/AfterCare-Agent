import { chromium, expect } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../.."),
  out = path.join(root, ".runtime/mobile-shop");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
  deviceScaleFactor: 1,
  locale: "zh-CN",
});
const origin = "http://localhost:8780",
  errors = [];
page.on("pageerror", (e) => errors.push(e.message));
async function fits() {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
}
async function onscreen(locator) {
  const box = await locator.boundingBox();
  expect(box).toBeTruthy();
  expect(box.y).toBeGreaterThanOrEqual(0);
  expect(box.y + box.height).toBeLessThanOrEqual(
    (await page.viewportSize()).height + 1,
  );
}
try {
  await page.goto(origin);
  const nav = page.getByRole("navigation", { name: "手机主导航" });
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  await fits();
  const navLinks = await nav.getByRole("link").all();
  const positions = await Promise.all(
    navLinks.map((link) => link.boundingBox()),
  );
  expect(new Set(positions.map((box) => Math.round(box.y))).size).toBe(1);
  await page.screenshot({ path: path.join(out, "home.png") });
  await nav.getByRole("link", { name: "分类", exact: true }).click();
  await page
    .locator(".category-bar")
    .getByRole("button", { name: "居家用品", exact: true })
    .click();
  await expect(page.locator(".product-grid article")).toHaveCount(24);
  await expect(page.locator(".product-grid article").first()).toContainText(
    "居家用品",
  );
  await page
    .locator(".category-bar")
    .getByRole("button", { name: "全部", exact: true })
    .click();
  await page.getByRole("link", { name: "查看无线耳机", exact: true }).click();
  await page.getByRole("button", { name: "AC-SKU-01", exact: true }).click();
  const buy = page.getByRole("button", { name: "加入购物车", exact: true });
  await page.evaluate(() => scrollTo(0, 0));
  await onscreen(buy);
  await page.screenshot({ path: path.join(out, "product.png") });
  await buy.click();
  await page.getByRole("button", { name: "一键体验商城" }).click();
  await expect(
    page.getByText("已加入购物车", { exact: false }).first(),
  ).toBeVisible();
  await page
    .locator(".purchase-cta")
    .getByRole("link", { name: "购物车", exact: true })
    .click();
  await expect(page.locator(".bag-total")).toContainText("¥51.00");
  const checkout = page.getByRole("button", { name: "去结算", exact: false });
  await onscreen(checkout);
  await onscreen(page.locator(".bag-total"));
  const navBounds = await nav.boundingBox();
  const totalBounds = await page.locator(".bag-total").boundingBox();
  expect(totalBounds.y + totalBounds.height).toBeLessThanOrEqual(
    navBounds.y + 1,
  );
  await page.screenshot({ path: path.join(out, "cart.png") });
  await checkout.click();
  await page.getByRole("button", { name: "确认模拟下单" }).click();
  await expect(
    page.getByRole("button", { name: "确认提货", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "确认提货", exact: true }).click();
  await expect(page.locator(".purchase-top").first()).toContainText("已完成");
  await page.screenshot({ path: path.join(out, "orders.png") });
  await page.getByRole("button", { name: "问这件商品", exact: true }).click();
  const chat = page.getByRole("dialog", { name: "在线客服" });
  await expect(chat.locator(".context-chip")).toContainText("AC-SKU-01");
  await page.screenshot({ path: path.join(out, "chat.png") });
  await page.setViewportSize({ width: 390, height: 500 });
  await chat.getByLabel("咨询内容").fill("能退吗？");
  await onscreen(chat.getByRole("button", { name: "发送", exact: true }));
  await page.screenshot({ path: path.join(out, "keyboard-height.png") });
  await chat.getByRole("button", { name: "关闭" }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await nav.getByRole("link", { name: "我的", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "体验会员", exact: true }),
  ).toBeVisible();
  await fits();
  await page.screenshot({ path: path.join(out, "account.png") });
  for (const width of [360, 430, 768, 1366]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(origin);
    await expect(page.locator(".product-grid article").first()).toBeVisible();
    await fits();
    await page.screenshot({ path: path.join(out, "home-" + width + ".png") });
  }
  expect(errors).toEqual([]);
  console.log(
    "passed: 360/390/430/768/1366 widths, categories, cart, native member session, real order pickup, full-screen item chat, reduced viewport input, account center",
  );
} finally {
  await browser.close();
}
