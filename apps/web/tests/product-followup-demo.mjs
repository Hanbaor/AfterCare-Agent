import { chromium, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../../..");
const out = path.join(root, "artifacts/product-followup");
const origin = "http://localhost:8780";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: "zh-CN" });
const page = await context.newPage();
page.setDefaultTimeout(30000);
const result = { status: "running", mode: "actual UI + worker + MCP + merchant; fresh experience member", turns: [] };
async function api(name, body) {
  const me = await (await context.request.get(origin + "/api/me")).json();
  const response = body === undefined
    ? await context.request.get(origin + "/api/" + name)
    : await context.request.post(origin + "/api/" + name, { headers: { "X-CSRF": me.csrf }, data: body });
  expect(response.ok()).toBeTruthy();
  return response.json();
}
async function say(text) {
  const count = await page.locator(".bubble:not(.mine)").count();
  await page.getByLabel("咨询内容").fill(text);
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await expect(page.locator(".bubble:not(.mine)")).toHaveCount(count + 1, { timeout: 45000 });
  const reply = await page.locator(".bubble:not(.mine)").last().innerText();
  result.turns.push({ input: text, reply });
  return reply;
}
try {
  await context.request.post(origin + "/api/shopping/experience", { headers: { Origin: origin }, data: {} });
  await page.goto(origin);
  await page.locator(".floating-help").click();
  await say("推荐50元以内的鼠标");
  const chat = (await api("chats"))[0].id;
  const events = await api("chats/" + chat + "/events");
  const catalogue = events.find(e => e.body.name === "search_products").body.result.data.items;
  expect(catalogue.length).toBeGreaterThan(1);
  const first = catalogue[0], second = catalogue[1];
  expect(await say("第二款是什么牌子的？")).toContain(second.brand);
  const white = second.variants.filter(v => v.attributes.some(a => a.key === "颜色" && a.value.includes("白")));
  expect(white.length).toBe(1);
  expect(await say("这款有白色吗？")).toContain(white[0].label);
  expect(await say("多少钱？")).toContain((white[0].price_cents / 100).toFixed(2));
  expect(await say("那第一款呢？")).toContain(first.name);
  expect(await say("那第二款呢？")).toContain(second.name);
  await page.reload();
  await page.locator(".floating-help").click();
  await expect(page.locator(".bubble:not(.mine)")).toHaveCount(result.turns.length);
  expect(await say("那就来两件")).toContain(second.name);
  expect((await api("shopping/cart")).lines).toHaveLength(0);
  const card = page.locator(".cart-assistance").last();
  await expect(card.getByLabel("商品规格")).toHaveValue(white[0].sku);
  await expect(card.getByLabel("加入数量")).toHaveValue("2");
  await card.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(out, "selected-mobile.png") });
  await card.getByRole("button", { name: "核对后加入", exact: true }).click();
  await card.getByRole("button", { name: "确认加入购物车", exact: true }).click();
  await expect.poll(async () => (await api("shopping/cart")).lines[0]?.quantity).toBe(2);
  expect((await api("shopping/cart")).lines[0].sku).toBe(white[0].sku);
  expect(await say("这款支持蓝牙吗？")).toContain("暂时不能确认");
  await page.setViewportSize({ width: 1366, height: 900 });
  await page.reload();
  await page.locator(".floating-help").click();
  await expect(page.locator(".product-context-chip")).toContainText(second.name);
  await page.screenshot({ path: path.join(out, "restored-desktop.png") });
  const count = "import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
  const modelAttempts = Number(execFileSync("uv", ["run", "--locked", "python", "-c", count, chat], { cwd: root, encoding: "utf8" }).trim());
  Object.assign(result, { status: "passed", chat, first: first.id, second: second.id, sku: white[0].sku, model_attempts: modelAttempts,
    checks: ["ordinal follows displayed catalogue", "brand comes from merchant", "colour price follow-up stays on chosen SKU", "original candidate order survives detail reads", "focus and question survive reload", "preview carries colour and quantity", "no cart mutation until customer confirmation", "actual merchant cart has chosen SKU twice", "unsupported Bluetooth not invented"] });
  writeFileSync(path.join(out, "trace.json"), JSON.stringify(await api("chats/" + chat + "/events"), null, 2));
} catch (error) {
  result.status = "failed";
  result.error = String(error);
  await page.screenshot({ path: path.join(out, "failure.png") });
  throw error;
} finally {
  writeFileSync(path.join(out, "result.json"), JSON.stringify(result, null, 2));
  await browser.close();
}

