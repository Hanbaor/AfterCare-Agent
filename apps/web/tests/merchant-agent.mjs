import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { randomBytes, randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { chromium, expect } from "@playwright/test";

const root = "http://localhost:8780";
const browser = await chromium.launch();
const creds = JSON.parse(readFileSync("../../.runtime/accounts.json", "utf8"));
const nonce = randomBytes(4).toString("hex");
const fixtures = [];
const errors = [];
const grants = ["order_read", "return_prepare", "return_submit"];
const reason = "尺寸不适合我的设备，需要退货。";

async function context(mobile = false) {
  return browser.newContext(mobile
    ? { viewport: { width: 390, height: 895 }, isMobile: true, deviceScaleFactor: 1.5, hasTouch: true, locale: "zh-CN" }
    : { viewport: { width: 1360, height: 960 }, locale: "zh-CN" });
}
async function pageFor(ctx) {
  const page = await ctx.newPage();
  page.on("pageerror", error => errors.push(error.message));
  return page;
}
async function data(response, code = 200) {
  if (response.status() !== code) throw Error(response.url() + " returned " + response.status() + " " + (await response.text()).slice(0, 450));
  return response.json();
}
async function get(ctx, path, code = 200) {
  return data(await ctx.request.get(root + "/api/" + path), code);
}
async function post(ctx, path, value = {}, code = 200, auth = true) {
  const headers = { origin: root };
  if (auth) headers["x-csrf"] = (await get(ctx, "me")).csrf;
  return data(await ctx.request.post(root + "/api/" + path, { headers, data: value }), code);
}
async function store(operator, suffix, name, title, price) {
  const ctx = await context();
  const username = "agentqa_" + nonce + "_" + suffix;
  const password = randomBytes(24).toString("base64url");
  const shop = await post(ctx, "merchant/register", {
    username, password, name, contact_email: "item-agent-qa@example.test",
  }, 201, false);
  await post(operator, "merchant/applications/" + shop.id, { decision: "approve", shop: "mall" });
  await post(ctx, "login", { name: username, password }, 200, false);
  const draft = await post(ctx, "merchant/products", {
    request_id: randomUUID(), name: title, brand: "验收品牌", category: "音频与效果器",
    variant: "标准版", price_cents: price, stock: 12,
  }, 201);
  const row = (await get(ctx, "merchant/catalog")).items.find(item => item.id === draft.id);
  const fixture = { ctx, name, title, shopId: shop.id, productId: draft.id, sku: row.sku_code };
  fixtures.push(fixture);
  await publish(fixture, true);
  return fixture;
}
async function publish(store, published) {
  const row = (await get(store.ctx, "merchant/catalog")).items.find(item => item.id === store.productId);
  if (Boolean(row.publish_status) === published) return;
  await post(store.ctx, "merchant/catalog", {
    id: store.productId, sku: row.sku_code, stock: row.stock, published,
    expected_stock: row.stock, expected_published: !published,
  });
}
async function setGrant(store, permissions) {
  const profile = await get(store.ctx, "merchant/store");
  return post(store.ctx, "merchant/agent", { enabled: true, permissions, version: profile.version });
}
async function buy(buyer, products) {
  for (const item of products) await post(buyer, "shopping/cart", { sku: item.sku, previous: 0, quantity: 1 });
  const basket = await get(buyer, "shopping/cart");
  const receipt = await post(buyer, "shopping/checkout", {
    operation: randomUUID(), version: basket.version, skus: products.map(item => item.sku),
  });
  const orders = await get(buyer, "shopping/orders?keyword=" + receipt.order_sn);
  const order = orders.items[0].order_ref;
  for (const item of products) await post(item.ctx, "merchant/orders/" + order + "/ready", {
    operation_id: randomUUID(), buyer_note: "请到本店服务台提货。",
  });
  await post(buyer, "shopping/pickup/" + order);
  return get(buyer, "shopping/orders/" + order);
}
async function tool(buyer, name, value, code = 200) {
  return post(buyer, "tools/" + name, value, code);
}
function buyerLine(order, store) {
  return order.sections.find(section => section.store_id === store.shopId).items[0];
}
async function commitManual(buyer, item) {
  const action = await tool(buyer, "prepare_return_application", {
    order_item_ref: item, reason_code: "UNWANTED", reason,
  });
  const approved = await post(buyer, "confirm/" + action.action_ref, { hash: action.hash, version: action.version, approve: true });
  assert.equal(approved.state, "APPROVED");
  const receipt = await tool(buyer, "commit_return_application", { action_ref: action.action_ref });
  assert.equal(receipt.state, "SUCCEEDED");
  return receipt;
}
async function agentTool(buyer, name, args) {
  const { owner } = await get(buyer, "me");
  const code = `
import asyncio, json, sys
from aftercare.client import client

async def run():
    async with client(sys.argv[1], "mall", agent=True) as sdk:
        result = await sdk.call_tool(sys.argv[2], json.loads(sys.argv[3]))
        print(json.dumps(result.structured_content))

asyncio.run(run())
`;
  return JSON.parse(execFileSync(".venv/bin/python", ["-c", code, owner, name, JSON.stringify(args)], {
    cwd: "../..", encoding: "utf8", timeout: 25000,
  }));
}
async function issueAgentDraft(buyer, item) {
  const r = await agentTool(buyer, "prepare_return_application", {
    order_item_ref: item, reason_code: "UNWANTED", reason,
  });
  assert.equal(r.ok, true, JSON.stringify(r.error));
  return r.data;
}
async function trackItem(page, previousChats, buyer, item, expectedText) {
  const drawer = page.getByRole("dialog", { name: "在线客服" });
  const chip = drawer.getByRole("button", { name: "查询这件商品的售后进度", exact: true });
  const [result] = await Promise.all([
    page.waitForResponse(response => response.url().endsWith("/api/messages") && response.request().method() === "POST"),
    chip.click(),
  ]);
  assert.equal(result.status(), 200);
  const payload = result.request().postDataJSON();
  assert.equal(payload.customer_intent.kind, "item_after_sales");
  if (!previousChats) assert.equal(payload.order_item_ref, item);
  const { chat } = await result.json();
  await expect.poll(async () => {
    const rows = await get(buyer, "chats/" + chat + "/events");
    return rows.find(row => row.kind === "assistant" && row.body.job_id === payload.message_id)?.body?.message || "";
  }, { timeout: 40000 }).toContain(expectedText);
  const events = await get(buyer, "chats/" + chat + "/events");
  const calls = events.filter(row => row.kind === "tool" && row.body.job_id === payload.message_id);
  const filtered = calls.find(row => row.body.name === "list_after_sales");
  assert.equal(filtered.body.arguments.order_item_ref, item);
  assert.equal(filtered.body.result.ok, true);
  assert.ok(calls.every(row => row.body.name !== "search_after_sales_records" && row.body.name !== "check_return_eligibility"));
  return { drawer, filtered, chat, calls };
}

try {
  const operator = await context();
  await post(operator, "login", { name: "operator", password: creds.operator }, 200, false);
  const a = await store(operator, "a", "松屿数码专营店", "松屿编织耳机线", 6980);
  const b = await store(operator, "b", "微岛生活用品店", "微岛随行收纳包", 4280);
  await post(a.ctx, "merchant/agent/apply");
  await setGrant(a, grants);
  assert.equal((await get(b.ctx, "merchant/store")).agent_enabled, false);

  const buyer = await context(true);
  const credentials = { name: "buyer_" + nonce, password: randomBytes(24).toString("base64url") };
  const page = await pageFor(buyer);
  await page.goto(root + "/bag");
  await page.getByRole("button", { name: "没有账号？免费注册", exact: true }).click();
  await page.getByLabel("账号", { exact: true }).fill(credentials.name);
  await page.getByLabel("密码", { exact: true }).fill(credentials.password);
  await page.getByRole("button", { name: "注册并登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "购物车还是空的" })).toBeVisible({ timeout: 20000 });
  assert.equal((await get(buyer, "me")).owner, credentials.name);
  const order = await buy(buyer, [a, b]);
  await post(buyer, "logout");
  await post(buyer, "shopping/register", credentials, 409, false);
  await get(buyer, "me", 401);
  await post(buyer, "login", credentials, 200, false);
  assert.equal((await get(buyer, "shopping/orders/" + order.order_ref)).order_sn, order.order_sn);
  const aItem = buyerLine(order, a).order_item_ref;
  const bItem = buyerLine(order, b).order_item_ref;
  const bClaim = await commitManual(buyer, bItem);
  const blocked = await agentTool(buyer, "list_after_sales", { order_item_ref: bItem });
  assert.equal(blocked.error.code, "MERCHANT_PERMISSION_DENIED");
  const foreignBuyer = await context();
  await post(foreignBuyer, "shopping/experience", {}, 200, false);
  await tool(foreignBuyer, "list_after_sales", { order_item_ref: aItem }, 409);

  await page.goto(root + "/orders?detail=" + order.order_ref);
  await expect(page.getByRole("heading", { name: "订单详情", exact: true })).toBeVisible();
  await page.getByRole("listitem").filter({ has: page.getByRole("link", { name: a.title, exact: true }) })
    .getByRole("button", { name: "售后咨询", exact: true }).click();
  const first = await trackItem(page, false, buyer, aItem, "这件商品暂无可核对的售后申请");
  assert.deepEqual(first.filtered.body.result.data.applications, []);
  await expect(first.drawer.getByText("这件商品暂无可核对的售后申请或待确认方案。")).toBeVisible();
  await first.drawer.getByRole("button", { name: "申请整项退货", exact: true }).click();
  await first.drawer.getByLabel("退货原因类型").selectOption("UNWANTED");
  await first.drawer.getByLabel("原因说明").fill(reason);
  const [draftPost] = await Promise.all([
    page.waitForResponse(response => response.url().endsWith("/api/messages") && response.request().method() === "POST"),
    first.drawer.getByRole("button", { name: "生成退货方案", exact: true }).click(),
  ]);
  const draftJob = draftPost.request().postDataJSON().message_id;
  const confirmLink = first.drawer.getByRole("link", { name: /打开确认页/ });
  await expect(confirmLink).toBeVisible({ timeout: 45000 });
  const events = await get(buyer, "chats/" + first.chat + "/events");
  const draftTool = events.find(row => row.kind === "tool" && row.body.job_id === draftJob && row.body.name === "prepare_return_application");
  assert.equal(draftTool.body.result.ok, true);
  const draft = draftTool.body.result.data;
  await confirmLink.click();
  await expect(page.getByRole("button", { name: "确认并提交申请", exact: true })).toBeVisible();
  const merchant = await pageFor(a.ctx);
  await merchant.goto(root + "/merchant");
  await merchant.getByRole("button", { name: "买家 Agent 授权", exact: true }).click();
  const readOrders = merchant.getByRole("checkbox", { name: /查询订单/ });
  const prepare = merchant.getByRole("checkbox", { name: /生成退货方案/ });
  const submit = merchant.getByRole("checkbox", { name: /提交售后申请/ });
  await readOrders.uncheck();
  await expect(prepare).not.toBeChecked();
  await expect(submit).not.toBeChecked();
  await submit.check();
  await expect(readOrders).toBeChecked();
  await expect(prepare).toBeChecked();
  await merchant.getByRole("checkbox", { name: /提交售后申请/ }).uncheck();
  await merchant.getByRole("button", { name: "保存授权配置", exact: true }).click();
  await expect(merchant.getByText("授权已更新", { exact: true })).toBeVisible();
  assert.equal((await get(buyer, "confirm/" + draft.action_ref)).state, "REJECTED");
  await page.getByRole("button", { name: "确认并提交申请", exact: true }).click();
  await expect(page.getByRole("heading", { name: "店铺授权已变更", exact: true })).toBeVisible();

  const refused = await get(buyer, "confirm/" + draft.action_ref);
  assert.equal(refused.state, "REJECTED");
  assert.equal(refused.confirmed_at, null);
  assert.equal(refused.last_error.code, "MERCHANT_PERMISSION_DENIED");
  assert.equal(refused.application, null);
  assert.equal((await tool(buyer, "list_after_sales", { order_item_ref: aItem })).applications.length, 0);
  const beforeManual = await tool(buyer, "list_after_sales", { order_ref: order.order_ref });
  assert.deepEqual(beforeManual.applications.map(entry => entry.application_ref), [bClaim.application]);

  await page.getByRole("link", { name: "前往买家售后", exact: true }).click();
  await expect(page.getByRole("heading", { name: "申请售后", exact: true })).toBeVisible();
  await page.getByLabel(/申请原因/).selectOption("UNWANTED");
  await page.getByLabel(/补充说明/).fill(reason);
  await page.getByRole("button", { name: "下一步，核对申请", exact: true }).click();
  await page.waitForURL(url => url.pathname.startsWith("/confirm/"));
  assert.notEqual(page.url().split("/confirm/")[1], draft.action_ref);
  await page.getByRole("button", { name: "确认并提交申请", exact: true }).click();
  await expect(page.getByRole("heading", { name: "售后申请已登记", exact: true })).toBeVisible({ timeout: 35000 });
  const aReceipts = (await tool(buyer, "list_after_sales", { order_item_ref: aItem })).applications;
  assert.equal(aReceipts.length, 1);
  assert.notEqual(aReceipts[0].application_ref, bClaim.application);

  await page.goto(root + "/orders?detail=" + order.order_ref);
  await page.getByRole("listitem").filter({ has: page.getByRole("link", { name: a.title, exact: true }) })
    .getByRole("button", { name: "售后咨询", exact: true }).click();
  const second = await trackItem(page, true, buyer, aItem, "待商家审核");
  assert.deepEqual(second.filtered.body.result.data.applications.map(row => row.application_ref), [aReceipts[0].application_ref]);
  await expect(second.drawer.getByText(/的售后目前为「待商家审核」/).first()).toBeVisible();
  await expect(second.drawer.getByRole("button", { name: "查询这件商品的售后进度", exact: true })).toBeVisible();


  await setGrant(a, grants);
  const secondOrder = await buy(buyer, [a]);
  const otherItem = buyerLine(secondOrder, a).order_item_ref;
  const preApproved = await issueAgentDraft(buyer, otherItem);
  assert.equal((await post(buyer, "confirm/" + preApproved.action_ref, {
    hash: preApproved.hash, version: preApproved.version, approve: true,
  })).state, "APPROVED");
  await setGrant(a, grants.slice(0, 2));
  assert.equal((await get(buyer, "confirm/" + preApproved.action_ref)).state, "REJECTED");
  await setGrant(a, grants);
  const notCommitted = await tool(buyer, "commit_return_application", { action_ref: preApproved.action_ref });
  assert.equal(notCommitted.state, "REJECTED");
  assert.ok(notCommitted.confirmed_at);
  assert.equal(notCommitted.last_error.code, "MERCHANT_PERMISSION_DENIED");
  assert.equal((await tool(buyer, "list_after_sales", { order_item_ref: otherItem })).applications.length, 0);
  const nextOrder = await buy(buyer, [a]);
  const nextItem = buyerLine(nextOrder, a).order_item_ref;
  const waiting = await issueAgentDraft(buyer, nextItem);
  const manual = await tool(buyer, "prepare_return_application", {
    order_item_ref: nextItem, reason_code: "UNWANTED", reason,
  });
  assert.notEqual(manual.action_ref, waiting.action_ref);
  assert.equal(manual.version, waiting.version + 1);
  assert.equal((await get(buyer, "confirm/" + waiting.action_ref)).state, "SUPERSEDED");
  await post(buyer, "confirm/" + manual.action_ref, {
    hash: manual.hash, version: manual.version, approve: false,
  });
  const delegated = await issueAgentDraft(buyer, nextItem);
  await post(buyer, "confirm/" + delegated.action_ref, {
    hash: delegated.hash, version: delegated.version, approve: true,
  });
  const submitted = await agentTool(buyer, "commit_return_application", { action_ref: delegated.action_ref });
  assert.equal(submitted.data.state, "SUCCEEDED");
  const application = submitted.data.application;
  const review = { operation_id: randomUUID(), decision: "approve", buyer_note: "请携商品到服务台退货。" };
  await post(b.ctx, "merchant/returns/" + application, review, 404);
  await post(a.ctx, "merchant/returns/" + application, review);
  await post(a.ctx, "merchant/returns/" + application, {
    operation_id: randomUUID(), decision: "receive", buyer_note: "已收到商品。",
  });
  const completed = await agentTool(buyer, "get_after_sales_application", { application_ref: application });
  assert.equal(completed.data.status, "处理完成");
  assert.equal(completed.data.order_item_ref, nextItem);
  assert.deepEqual(errors, []);
  console.log("Verified buyer line scope with another seller's real return, merchant revocation before and after approval, fresh buyer self-service receipt, and independent Agent tracking.");
} finally {
  const failed = [];
  for (const item of fixtures) {
    try { await publish(item, false); } catch (error) { failed.push(error.message); }
  }
  await browser.close();
  if (failed.length) throw Error("Fixture cleanup failed: " + failed.join("\n"));
}
