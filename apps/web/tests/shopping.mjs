import { chromium, expect } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../..");
const manual = process.argv.includes("--form");
const dir =
  process.env.SHOP_SCREEN_DIR ||
  path.join(
    root,
    manual ? ".runtime/studio-form-screens" : "artifacts/screens/shopping",
  );
mkdirSync(dir, { recursive: true });
const base = "http://localhost:8780";
const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  locale: "zh-CN",
});
const page = await ctx.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.setDefaultTimeout(30000);
try {
  await page.goto(base);
  await expect(
    page.getByRole("link", { name: "查看无线耳机", exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: path.join(dir, "home.png") });
  await page.getByRole("link", { name: "查看无线耳机", exact: true }).click();
  await page.getByRole("button", { name: "AC-SKU-01", exact: true }).click();
  await expect(page.getByRole("heading", { name: "¥51.00" })).toBeVisible();
  await page.screenshot({ path: path.join(dir, "product.png") });
  await page.getByRole("button", { name: "增加数量" }).click();
  await page.getByRole("button", { name: "加入购物车", exact: true }).click();
  await page.getByRole("button", { name: "一键体验商城" }).click();
  await expect(
    page.getByText("已加入购物车", { exact: false }).first(),
  ).toBeVisible();
  await page.getByRole("link", { name: "查看购物车", exact: false }).click();
  await page.reload();
  await expect(page.locator(".bag-total")).toContainText("¥102.00");
  await page.getByRole("button", { name: "去结算" }).click();
  await page.screenshot({ path: path.join(dir, "checkout.png") });
  const sent = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/shopping/checkout") &&
      r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "确认模拟下单" }).click();
  const result = await sent;
  expect(result.ok()).toBeTruthy();
  await page.waitForURL("**/orders?number=*");
  const number = new URL(page.url()).searchParams.get("number");
  const me = await (await page.request.get(base + "/api/me")).json();
  const again = await page.request.post(base + "/api/shopping/checkout", {
    headers: { "X-CSRF": me.csrf },
    data: result.request().postDataJSON(),
  });
  const receipt = await again.json();
  expect(receipt.order_sn).toBe(number);
  await expect(page.locator(".purchase").first()).toContainText(
    receipt.order_sn,
  );
  await page.getByRole("button", { name: "确认提货", exact: true }).click();
  await expect(page.locator(".purchase").first()).toContainText("已完成");
  await page
    .getByRole("button", { name: "问这件商品", exact: true })
    .first()
    .click();
  const chat = page.getByRole("dialog", { name: "在线客服" });
  await expect(chat.locator(".context-chip")).toContainText("AC-SKU-01");
  let outcome = { receipt, model: "not_run", errors };
  if (manual || process.argv.includes("--live")) {
    const message = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/messages") && r.request().method() === "POST",
    );
    if (manual) {
      await chat
        .getByRole("button", { name: "申请整项退货", exact: true })
        .click();
      await chat.getByLabel("原因说明").fill("右耳无声，更换音源后仍然如此。");
      await chat
        .getByRole("button", { name: "生成退货方案", exact: true })
        .click();
    } else {
      await chat
        .getByLabel("咨询内容")
        .fill("右耳没有声音，帮我把这副耳机整项退了。");
      await chat.getByRole("button", { name: "发送", exact: true }).click();
    }
    const id = (await (await message).json()).chat;
    await expect(
      chat.getByRole("link", { name: "打开确认页", exact: false }),
    ).toBeVisible({ timeout: 170000 });
    await page.screenshot({ path: path.join(dir, "service.png") });
    const events = await (
      await page.request.get(base + "/api/chats/" + id + "/events")
    ).json();
    const proposal = events.find(
      (e) => e.body.name === "prepare_return_application",
    )?.body.result?.data;
    expect(proposal.proposal.amount_cents).toBe(10200);
    expect(proposal.proposal.quantity).toBe(2);
    expect(events.filter((e) => e.kind === "user")).toHaveLength(1);
    await chat.getByRole("link", { name: "打开确认页" }).click();
    await page.getByRole("button", { name: "确认提交退货申请" }).click();
    await page.getByRole("link", { name: "返回客服对话" }).click();
    await expect(page.getByText(/退货申请已登记。申请编号/).last()).toBeVisible(
      { timeout: 170000 },
    );
    const final = await (
      await page.request.get(base + "/api/chats/" + id + "/events")
    ).json();
    const application = final.find(
      (e) => e.body.name === "get_after_sales_application",
    ).body.result.data;
    outcome = {
      ...outcome,
      chat: id,
      model: manual ? "explicit_form" : "live",
      proposal: proposal.action_ref,
      application,
      tools: final
        .filter((e) => e.kind === "tool")
        .map((e) => ({ name: e.body.name, trace: e.body.result.trace_id })),
      customerMessages: final.filter((e) => e.kind === "user").length,
    };
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base + "/products/83000");
  await expect(page.getByRole("button", { name: "加入购物车" })).toBeVisible();
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("Mobile layout overflow");
  await page.screenshot({ path: path.join(dir, "mobile-product.png") });
  if (errors.length) throw Error(errors.join("\n"));
  console.log(JSON.stringify(outcome));
  if (outcome.model !== "not_run")
    writeFileSync(
      path.join(
        root,
        manual ? ".runtime/shopping-form.json" : ".runtime/shopping-live.json",
      ),
      JSON.stringify(outcome, null, 2),
    );
} finally {
  await browser.close();
}
