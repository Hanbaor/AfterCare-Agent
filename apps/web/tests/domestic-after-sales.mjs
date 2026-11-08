import { chromium, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../.."),
  out = path.join(root, "artifacts/domestic-ux");
mkdirSync(out, { recursive: true });
const accounts = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const fixture = () =>
  JSON.parse(
    execFileSync(
      "uv",
      [
        "run",
        "--locked",
        "python",
        "-c",
        "import sys,json;sys.path.insert(0,'tests');from conftest import fixture_order;print(json.dumps(fixture_order('mall')))",
      ],
      { cwd: root, encoding: "utf8" },
    ),
  );
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
  locale: "zh-CN",
});
const page = await context.newPage(),
  errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const origin = "http://localhost:8780";
const report = {
  status: "running",
  runtime: "local WSL Ubuntu / Chromium mobile emulation",
  checks: [],
};
async function snap(name) {
  await page.evaluate(() => scrollTo(0, 0));
  await page.screenshot({
    path: path.join(out, name + ".png"),
    fullPage: true,
  });
}
async function fit() {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
}
async function tool(name, body) {
  const me = await (await context.request.get(origin + "/api/me")).json();
  const r = await context.request.post(origin + "/api/tools/" + name, {
    headers: { "X-CSRF": me.csrf },
    data: body,
  });
  expect(r.status()).toBe(200);
  return r.json();
}
try {
  expect(
    (
      await context.request.post(origin + "/api/login", {
        data: { name: "demo6", password: accounts.demo6, shop: "mall" },
      })
    ).status(),
  ).toBe(200);
  const [order, item] = fixture();
  await page.goto(origin + "/orders?number=QA" + order);
  await page.getByRole("link", { name: "申请售后", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "申请售后", exact: true }),
  ).toBeVisible();
  await page.getByLabel("申请原因", { exact: false }).selectOption("UNWANTED");
  await page
    .getByLabel("补充说明", { exact: false })
    .fill("买重复了，不再需要，请办理整项退货。");
  await page.reload();
  await expect(page.getByLabel("补充说明", { exact: false })).toHaveValue(
    "买重复了，不再需要，请办理整项退货。",
  );
  await fit();
  await snap("apply-mobile");
  await page
    .getByRole("button", { name: "下一步，核对申请", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "核对售后申请", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".care-details")).toContainText("147.00");
  await snap("confirm-mobile");
  const action = page.url().split("/confirm/")[1];
  await page
    .getByRole("button", { name: "确认并提交申请", exact: true })
    .dblclick();
  await expect(
    page.getByRole("heading", { name: "售后申请已登记", exact: true }),
  ).toBeVisible({ timeout: 30000 });
  await page.getByRole("link", { name: "查看售后详情", exact: true }).click();
  await expect(page.locator(".care-status-banner h2")).toHaveText("待商家审核");
  await page.reload();
  await expect(page.locator(".care-status-banner h2")).toHaveText("待商家审核");
  const sales = await tool("list_after_sales", { order_ref: order });
  expect(sales.applications).toHaveLength(1);
  report.order = order;
  report.item = item;
  report.action = action;
  report.application = sales.applications[0].application_ref;
  await snap("detail-mobile");
  for (const width of [360, 430, 768, 1366]) {
    await page.setViewportSize({ width, height: 900 });
    await fit();
  }
  await snap("detail-desktop");
  await page.goto(origin + "/returns");
  await expect(
    page.getByRole("tab", { name: "全部", exact: true }),
  ).toBeVisible();
  await page.getByLabel("搜索售后记录").fill(report.application);
  await page.getByRole("button", { name: "查询", exact: true }).click();
  await expect(page.locator(".care-record")).toHaveCount(1);
  await snap("records-desktop");
  report.checks.push(
    "order item entry",
    "form survives reload",
    "trusted confirmation auto submits",
    "double-click creates one application",
    "live merchant receipt",
    "refresh restores status",
    "five viewport widths",
    "record search",
  );

  const [, risk] = fixture();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(origin + "/returns?apply=" + risk);
  await page.getByLabel("申请原因", { exact: false }).selectOption("UNWANTED");
  await page
    .getByLabel("补充说明", { exact: false })
    .fill("我就是不想要了，想坑你钱");
  await page
    .getByRole("button", { name: "下一步，核对申请", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "需要人工核实", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "确认并提交申请", exact: true }),
  ).toHaveCount(0);
  await snap("review-mobile");
  report.checks.push("risk review does not expose confirmation");

  const [, repair] = fixture();
  await page.goto(origin + "/returns?apply=" + repair);
  await page.getByRole("button", { name: /维修咨询/ }).click();
  await page
    .getByLabel("问题描述", { exact: false })
    .fill("左耳没有声音，请客服核实检测安排。");
  await page.getByRole("button", { name: "提交咨询", exact: true }).click();
  await expect(page.locator(".support-status")).toHaveText("等待受理");
  await expect(page.locator(".support-section-title h2").last()).toHaveText(
    "维修咨询",
  );
  report.checks.push("repair service uses actual persistent thread");
  const ticket = new URL(page.url()).searchParams.get("ticket");
  const payload = execFileSync(
    "uv",
    [
      "run",
      "--locked",
      "python",
      "-c",
      "import sys;from PIL import Image;Image.new('RGB',(48,48),'red').save(sys.stdout.buffer,format='PNG')",
    ],
    { cwd: root },
  );
  await page
    .getByLabel("选择问题图片", { exact: true })
    .setInputFiles({
      name: "商品问题.png",
      mimeType: "image/png",
      buffer: payload,
    });
  await expect(page.locator(".care-attachment img")).toHaveCount(1);
  await expect(page.locator(".care-attachment img")).toHaveJSProperty(
    "naturalWidth",
    48,
  );
  await page.reload();
  await expect(page.locator(".care-attachment img")).toHaveCount(1);
  await snap("evidence-mobile");
  const other = await browser.newContext();
  await other.request.post(origin + "/api/login", {
    data: { name: "demo2", password: accounts.demo2, shop: "mall" },
  });
  const mediaUrl = await page
    .locator(".care-attachment img")
    .getAttribute("src");
  expect((await other.request.get(origin + mediaUrl)).status()).toBe(404);
  await other.close();
  report.ticket = ticket;
  report.checks.push(
    "private image upload and refresh",
    "image denied to another customer",
  );

  expect(errors).toEqual([]);
  report.status = "passed";
  report.browser_errors = errors;
  writeFileSync(path.join(out, "result.json"), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
} finally {
  await browser.close();
}
