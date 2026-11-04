import { chromium, expect } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../..");
const account = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const output =
  process.env.SHOP_SCREEN_DIR ||
  path.join(root, "artifacts/screens/storefront");
mkdirSync(output, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width: 1366, height: 900 },
  locale: "zh-CN",
});
const origin = "http://localhost:8780";
try {
  await page.goto(origin);
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: path.join(output, "home.png") });
  await page.getByRole("link", { name: "查看无线耳机", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "无线耳机", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "AC-SKU-01" }).click();
  await expect(page.getByRole("heading", { name: "¥51.00" })).toBeVisible();
  await page
    .locator(".product-actions")
    .getByRole("button", { name: "联系客服" })
    .click();
  const publicHelp = page.getByRole("dialog", { name: "商品咨询" });
  await publicHelp.getByRole("button", { name: "当前规格多少钱？" }).click();
  await expect(publicHelp.locator(".bubble").last()).toContainText("¥51.00");
  await publicHelp.getByRole("button", { name: "咨询售后客服" }).click();
  const login = page.getByRole("dialog");
  await login.getByLabel("账号", { exact: true }).fill("demo1");
  await login.getByLabel("密码", { exact: true }).fill(account.demo1);
  await login.getByRole("button", { name: "登录", exact: true }).click();
  await expect(
    page
      .getByRole("dialog", { name: "在线客服" })
      .getByText(/无线耳机 · AC-SKU-01/),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/products\/83000$/);
  await page
    .getByRole("link", { name: "我的订单", exact: true })
    .first()
    .click();
  await page.getByLabel("查找订单").fill("AC900100");
  await page.getByRole("button", { name: "查询", exact: true }).click();
  const order = page.locator(".purchase").filter({ hasText: "订单 AC900100" });
  const line = order.locator(".purchase-line").filter({ hasText: "AC-SKU-00" });
  await expect(line).toBeVisible();
  await line.getByRole("button", { name: "问这件商品" }).click();
  const chat = page.getByRole("dialog", { name: "在线客服" });
  await expect(chat.locator(".context-chip")).toContainText("订单 AC900100");
  await expect(chat.locator(".context-chip")).toContainText("AC-SKU-00");
  await expect(page).toHaveURL(origin + "/orders");
  await page.screenshot({ path: path.join(output, "order-chat.png") });
  if (process.argv.includes("--live")) {
    await chat.getByRole("button", { name: "新会话" }).click();
    await chat
      .getByRole("textbox", { name: "咨询内容" })
      .fill(
        "这副耳机右边没声音，能退吗？请查一下我买的数量和退货条件。我先咨询。",
      );
    const submitted = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/messages") && r.request().method() === "POST",
    );
    await chat.getByRole("button", { name: "发送", exact: true }).click();
    const response = await submitted;
    const id = (await response.json()).chat;
    await expect(
      chat
        .locator(".bubble")
        .filter({ has: page.getByText("售后助手", { exact: true }) }),
    ).toBeVisible({ timeout: 190000 });
    const events = await (
      await page.request.get(origin + "/api/chats/" + id + "/events")
    ).json();
    const verified = events.filter(
      (e) => e.kind === "tool" && e.body.result?.ok,
    );
    const reply = events.filter((e) => e.kind === "assistant").at(-1);
    if (!reply || reply.body.status !== "DONE" || !verified.length)
      throw Error("No verified model-backed answer");
    const quote = verified.find(
      (e) => e.body.name === "check_return_eligibility",
    )?.body.result.data;
    if (
      quote?.order_item_ref !== "9001000" ||
      quote?.sku !== "AC-SKU-00" ||
      quote.quantity !== 3 ||
      quote.amount_cents !== 14700 ||
      !quote.eligible
    )
      throw Error("Selected item was not verified");
    if (
      !verified.some((e) => e.body.name === "search_after_sales_policy") ||
      events.some((e) =>
        ["prepare_return_application", "commit_return_application"].includes(
          e.body.name,
        ),
      )
    )
      throw Error("Expected read-only, policy-backed consultation");
    await expect(chat.locator(".quote-card").first()).toContainText(
      "整项参考金额 ¥147.00",
    );
    if (
      !reply.body.message.includes("3 件") ||
      !reply.body.message.includes("147.00 元") ||
      reply.body.message.includes("441")
    )
      throw Error("Customer-facing total does not match the verified quote");
    console.log(
      JSON.stringify({
        chat: id,
        tools: verified.map((e) => ({
          name: e.body.name,
          trace: e.body.result.trace_id,
        })),
        quote,
        reply: reply.body.message,
      }),
    );
    await page.screenshot({ path: path.join(output, "answered.png") });
  }
  await page.keyboard.press("Escape");
  await expect(order).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(origin);
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("Mobile horizontal overflow");
  await page.screenshot({ path: path.join(output, "mobile-home.png") });
  console.log(
    "passed: public catalog, real SKU, guest login continuation, scoped item context, in-page dismissal, mobile layout",
  );
} finally {
  await browser.close();
}
