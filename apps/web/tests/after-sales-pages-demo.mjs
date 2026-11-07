import { chromium, expect } from "@playwright/test";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../.."), out = path.join(root, "artifacts/after-sales-pages"), origin = "http://localhost:8780";
mkdirSync(out, {recursive: true});
const credentials = JSON.parse(readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"));
const targets = JSON.parse(readFileSync(path.join(out, "browser-targets.json"), "utf8"));
const browser = await chromium.launch(), context = await browser.newContext({ viewport: {width: 1366, height: 900}, locale: "zh-CN" }), page = await context.newPage();
page.setDefaultTimeout(25000);
const report = {status: "running", mode: "actual WSL Chromium UI + worker + MCP; existing demo6 records; no model"};
async function api(name, body) {
  const me = await (await context.request.get(origin + "/api/me")).json();
  const r = body === undefined ? await context.request.get(origin + "/api/" + name) : await context.request.post(origin + "/api/" + name, {headers: {"X-CSRF": me.csrf}, data: body});
  expect(r.ok()).toBeTruthy();
  return r.json();
}
async function search(value) {
  await page.getByLabel("搜索售后记录").fill(value);
  await page.getByRole("button", {name: "查询", exact: true}).click();
}
try {
  const login = await context.request.post(origin + "/api/login", {headers: {Origin: origin}, data: {name: "demo6", password: credentials.demo6, shop: "mall"}});
  expect(login.ok()).toBe(true);
  await page.goto(origin + "/returns");
  await expect(page.locator(".care-record")).toHaveCount(20);
  await page.getByRole("button", {name: "加载更多记录", exact: true}).click();
  await expect(page.locator(".care-record")).toHaveCount(40);
  await search(targets["mall:applications"].last.application_ref);
  const appLink = page.locator('a[href="/returns?application=' + targets["mall:applications"].last.application_ref + '"]');
  await expect(page.locator(".sales-page-summary")).toBeVisible();
  for (let attempts = 0; attempts < 20 && !(await appLink.count()); attempts++) {
    const oldCount = await page.locator(".care-record").count();
    await page.getByRole("button", {name: "加载更多记录", exact: true}).click();
    await expect.poll(() => page.locator(".care-record").count()).toBeGreaterThan(oldCount);
  }
  await expect(appLink).toBeVisible();
  await page.screenshot({path: path.join(out, "old-application-desktop.png")});
  await appLink.click();
  await expect(page.locator(".care-product")).toContainText("QA-BLUE");
  await expect(page.locator(".care-product")).toContainText("3 件");
  await page.goto(origin + "/returns?kind=tasks");
  await expect(page.locator(".care-record")).toHaveCount(20);
  await page.getByRole("button", {name: "加载更多记录", exact: true}).click();
  await expect(page.locator(".care-record")).toHaveCount(40);
  await page.getByRole("tab", {name: /已结束/}).click();
  await expect(page.locator(".care-record")).toHaveCount(20);
  await search(targets["mall:tasks"].last.action_ref);
  await expect(page.locator(".care-record")).toHaveCount(1);
  await expect(page.locator('a[href="/confirm/' + targets["mall:tasks"].last.action_ref + '"]')).toBeVisible();
  await expect(page.locator(".care-record")).toContainText("申请确认已过期");
  await page.reload();
  await expect(page.locator(".care-record")).toHaveCount(1);
  await expect(page.getByLabel("搜索售后记录")).toHaveValue(targets["mall:tasks"].last.action_ref);
  await page.setViewportSize({width: 390, height: 844});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({path: path.join(out, "old-task-mobile.png")});
  await page.getByRole("tab", {name: /待我确认/}).click();
  await expect(page.locator(".care-empty")).toContainText("没有符合条件的记录");
  await page.goto(origin + "/returns?kind=tasks&status=progress");
  await expect(page.locator(".care-record")).toHaveCount(2);
  await expect(page.locator(".care-record").first()).toContainText("结果尚未核实");
  await page.screenshot({path: path.join(out, "unresolved-mobile.png")});
  const chat = (await api("messages", {message: "查询全部售后记录", message_id: crypto.randomUUID()})).chat;
  await page.goto(origin + "/orders?chat=" + chat);
  await expect(page.locator(".tracking-choices article")).toHaveCount(10, {timeout: 45000});
  await expect(page.locator(".tracking-choices article").first()).toContainText("人工核查中");
  await expect(page.locator(".tracking-choices")).toContainText("部分已登记");
  const events = await api("chats/" + chat + "/events");
  const toolEvents = events.filter(e => e.kind === "tool" && e.body.name === "search_after_sales_records");
  expect(toolEvents).toHaveLength(3);
  expect(toolEvents.every(e => e.body.result.ok)).toBe(true);
  const selected = events.findLast(e => e.kind === "after_sales_choices").body;
  expect(selected.has_more).toBe(true);
  expect(selected.partial).toBe(false);
  expect(selected.items[0].kind).toBe("action_status");
  const count = "import sys;from aftercare.db import db\nwith db() as c: print(c.execute('SELECT count(*) n FROM usage_attempt WHERE task=%s',(sys.argv[1],)).fetchone()['n'])";
  const attempts = Number(execFileSync("uv", ["run", "--locked", "python", "-c", count, chat], {cwd: root, encoding: "utf8"}).trim());
  expect(attempts).toBe(0);
  await page.locator(".tracking-choices").scrollIntoViewIfNeeded();
  await page.screenshot({path: path.join(out, "chat-tracking-mobile.png")});
  writeFileSync(path.join(out, "chat-trace.json"), JSON.stringify(events, null, 2));
  Object.assign(report, {status: "passed", chat, model_attempts: attempts, old_application: targets["mall:applications"].last.application_ref, old_task: targets["mall:tasks"].last.action_ref, checks: ["merchant and task next pages", "record beyond old 100/50 snapshot searchable", "merchant detail preserves actual SKU and quantity", "task expiry and status filter", "refresh retains query", "390px no horizontal overflow", "unresolved tasks keep warning", "worker uses new MCP pages", "pending work prioritized", "has-more candidate list marked"]});
} catch (e) {
  report.status = "failed"; report.error = String(e);
  await page.screenshot({path: path.join(out, "browser-failure.png")});
  throw e;
} finally {
  writeFileSync(path.join(out, "browser-result.json"), JSON.stringify(report, null, 2));
  await browser.close();
}

