import { chromium, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../../..");
const out = path.join(root, "artifacts/unified-service");
const origin = "http://localhost:8780";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: "zh-CN" });
const operator = await browser.newContext();
const page = await context.newPage();
page.setDefaultTimeout(30000);
const report = { status: "running", mode: "actual product page + Agent + MCP + merchant + operator API" };
async function api(ctx, name, data) {
  const me = await (await ctx.request.get(origin + "/api/me")).json();
  const response = data === undefined
    ? await ctx.request.get(origin + "/api/" + name)
    : await ctx.request.post(origin + "/api/" + name, { headers: { "X-CSRF": me.csrf }, data });
  expect(response.ok()).toBeTruthy();
  return response.json();
}
async function say(text) {
  const count = await page.locator(".bubble:not(.mine)").count();
  await page.getByLabel("咨询内容").fill(text);
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await expect(page.locator(".bubble:not(.mine)")).toHaveCount(count + 1, { timeout: 45000 });
  return page.locator(".bubble:not(.mine)").last().innerText();
}
try {
  await context.request.post(origin + "/api/shopping/experience", { headers: { Origin: origin }, data: {} });
  await page.goto(origin + "/products/83009");
  await page.getByRole("button", { name: "联系客服", exact: true }).click();
  await expect(page.getByLabel("咨询内容")).toBeVisible();
  await expect(page.getByLabel("商品问题")).toHaveCount(0);
  const product = await (await context.request.get(origin + "/api/catalog/83009")).json();
  const reply = await say("这个多少钱？");
  expect(reply).toContain(product.name);
  expect(reply).toContain(product.variants[0].label);
  expect(reply).toContain((product.variants[0].price_cents / 100).toFixed(2));
  const chat = (await api(context, "chats"))[0].id;
  const events = await api(context, "chats/" + chat + "/events");
  expect(events.filter(e => e.kind === "tool").map(e => e.body.name)).toEqual(["get_product"]);
  await say("请帮我联系人工客服，核实这款是否支持蓝牙");
  const card = page.locator(".chat-service-case").last();
  await expect(card).toContainText("服务进度会自动更新");
  const tickets = await api(context, "tickets");
  expect(tickets).toHaveLength(1);
  const ticket = tickets[0].id;
  await expect(card).toContainText("等待客服受理");
  await card.getByRole("button", { name: "补充说明 / 图片", exact: true }).click();
  await card.getByLabel("补充给客服").fill("QA 我还有补充，这段文字尚未发送。");
  const credentials = JSON.parse(readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"));
  const login = await operator.request.post(origin + "/api/login", {
    headers: { Origin: origin },
    data: { name: "operator", password: credentials.operator, shop: "mall" },
  });
  expect(login.ok()).toBeTruthy();
  const current = await api(operator, "ops/ticket/" + ticket);
  expect(current.facts.verified_steps.some(step => step.name === "get_product" && step.result.data.id === product.id)).toBe(true);
  const staffReply = "QA 已收到你的商品咨询，连接方式还需要向商家核实，核实前不会承诺支持蓝牙。";
  await api(operator, "ops/ticket/" + ticket, {
    version: current.version, status: "IN_PROGRESS", note: "QA 页面联调",
    response: staffReply, message_id: crypto.randomUUID(),
  });
  await expect(card.locator("blockquote")).toContainText(staffReply, { timeout: 20000 });
  await expect(card).toContainText("客服处理中");
  await expect(card.getByLabel("补充给客服")).toHaveValue("QA 我还有补充，这段文字尚未发送。");
  const updated = await api(context, "tickets/" + ticket);
  expect((await api(context, "tickets/" + ticket + "/updates?version=" + updated.version)).changed).toBe(false);
  const foreign = await browser.newContext();
  await foreign.request.post(origin + "/api/shopping/experience", { headers: { Origin: origin }, data: {} });
  expect((await foreign.request.get(origin + "/api/tickets/" + ticket + "/updates?version=0")).status()).toBe(404);
  await foreign.close();
  await card.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(out, "staff-reply-mobile.png") });
  await page.reload();
  await page.getByRole("button", { name: "联系客服", exact: true }).click();
  await expect(page.locator(".chat-service-case blockquote")).toContainText(staffReply);
  const count = "import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
  const modelAttempts = Number(execFileSync("uv", ["run", "--locked", "python", "-c", count, chat], { cwd: root, encoding: "utf8" }).trim());
  expect((await api(context, "shopping/cart")).lines).toHaveLength(0);
  Object.assign(report, { status: "passed", chat, ticket, product: product.id, model_attempts: modelAttempts,
    checks: ["logged-in product page uses real Agent chat", "selected SKU price checked once through MCP", "product context reaches human ticket", "staff reply arrives without refreshing page", "draft text survives background updates", "unchanged version returns small response", "foreign customer denied", "refresh reopens same conversation and reply", "no cart mutation"] });
  writeFileSync(path.join(out, "trace.json"), JSON.stringify(await api(context, "chats/" + chat + "/events"), null, 2));
} catch (error) {
  report.status = "failed"; report.failure = String(error);
  await page.screenshot({ path: path.join(out, "failure.png") });
  throw error;
} finally {
  writeFileSync(path.join(out, "result.json"), JSON.stringify(report, null, 2));
  await browser.close();
}

