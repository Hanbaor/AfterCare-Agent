import { execFileSync } from "node:child_process";
import { chromium, expect } from "@playwright/test";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../..");
const accounts = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const out = path.join(root, "artifacts/service-ui");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const customer = await browser.newContext({
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
  locale: "zh-CN",
});
const operator = await browser.newContext({
  viewport: { width: 1366, height: 1000 },
  locale: "zh-CN",
});
const errors = [];
async function login(context, name) {
  const result = await context.request.post("http://localhost:8780/api/login", {
    data: { name, password: accounts[name], shop: "mall" },
  });
  expect(result.status()).toBe(200);
}
async function fits(page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
}
try {
  await login(customer, "demo6");
  await login(operator, "operator");
  const p = await customer.newPage(),
    o = await operator.newPage();
  for (const page of [p, o])
    page.on("pageerror", (e) => errors.push(e.message));
  await p.goto("http://localhost:8780/support?category=REPAIR");
  await expect(
    p.getByRole("heading", { name: "每一个问题，都有后续。" }),
  ).toBeVisible();
  const subject =
    "耳机左侧偶发无声，更换手机后依然出现。请安排人工检测咨询。" + Date.now();
  await p.getByLabel("维修咨询", { exact: true }).fill(subject);
  await p.getByRole("button", { name: "提交给客服", exact: true }).click();
  await expect(p.locator(".support-status")).toHaveText("等待受理");
  const ticket = new URL(p.url()).searchParams.get("ticket");
  expect(ticket).toBeTruthy();
  await p
    .getByLabel("补充说明", { exact: true })
    .fill("补充：重新配对后也没有改善。");
  await p.getByRole("button", { name: "发送补充", exact: true }).click();
  await expect(p.locator(".support-message")).toHaveCount(2);
  await p.reload();
  await expect(p.locator(".support-message")).toHaveCount(2);
  await fits(p);
  await p.evaluate(() => scrollTo(0, 0));
  await p.screenshot({
    path: path.join(out, "customer-mobile.png"),
    fullPage: true,
  });
  await o.goto("http://localhost:8780/console?ticket=" + ticket);
  await expect(o.locator(".support-message")).toHaveCount(2);
  await o.getByLabel("处理状态", { exact: true }).selectOption("IN_PROGRESS");
  await o
    .getByLabel("内部备注", { exact: true })
    .fill("QA 内部核对备注，顾客不可见");
  await o
    .getByLabel("回复顾客", { exact: true })
    .fill(
      "已收到你的故障说明。请保留商品和配件，客服将进一步确认检测安排；目前尚未维修，也未产生费用。",
    );
  await o.getByRole("button", { name: "保存并回复", exact: true }).click();
  await expect(o.locator(".support-message")).toHaveCount(3);
  await fits(o);
  await o.evaluate(() => scrollTo(0, 0));
  await o.screenshot({
    path: path.join(out, "operator-desktop.png"),
    fullPage: true,
  });
  await p.getByRole("button", { name: "刷新回复", exact: true }).click();
  await expect(p.locator(".support-status")).toHaveText("客服处理中");
  await expect(p.locator(".support-message.operator")).toContainText(
    "目前尚未维修",
  );
  await expect(p.locator("body")).not.toContainText("QA 内部核对备注");
  await p.evaluate(() => scrollTo(0, 0));
  await p.screenshot({
    path: path.join(out, "customer-reply-mobile.png"),
    fullPage: true,
  });
  for (const width of [360, 430, 768, 1366]) {
    await p.setViewportSize({ width, height: 900 });
    await fits(p);
  }
  // User can recover from transport errors without losing typed text.
  await p.route("**/api/tickets/" + ticket + "/messages", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "QA temporary outage" }),
    }),
  );
  await p.getByLabel("补充说明", { exact: true }).fill("请继续跟进，谢谢");
  await p.getByRole("button", { name: "发送补充", exact: true }).click();
  await expect(p.getByRole("alert")).toContainText("QA temporary outage");
  await expect(p.getByLabel("补充说明", { exact: true })).toHaveValue(
    "请继续跟进，谢谢",
  );
  await p.unrouteAll();
  await p.getByRole("button", { name: "发送补充", exact: true }).click();
  await expect(p.locator(".support-message")).toHaveCount(4);
  const fixture = JSON.parse(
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
  await p.goto("http://localhost:8780/service");
  await p.getByPlaceholder("输入商品名称或订单号").fill("QA" + fixture[0]);
  await p.getByRole("button", { name: "查询", exact: true }).click();
  await p
    .locator("button.order")
    .filter({ hasText: "QA" + fixture[0] })
    .click();
  await p.locator("button.order").filter({ hasText: "验收耳机" }).click();
  await p
    .getByLabel("退货原因", { exact: true })
    .fill("我就是不想要了，想坑你钱");
  await p.getByRole("button", { name: "生成申请方案", exact: true }).click();
  await expect(
    p.getByRole("heading", { name: "需要人工核查", exact: true }),
  ).toBeVisible();
  await expect(
    p.getByRole("link", { name: "前往本人确认页", exact: true }),
  ).toHaveCount(0);
  expect(errors).toEqual([]);
  writeFileSync(
    path.join(out, "result.json"),
    JSON.stringify(
      {
        status: "passed",
        ticket,
        viewports: [360, 390, 430, 768, 1366],
        checks: [
          "UI create",
          "customer follow-up",
          "operator reply",
          "refresh recovery",
          "private note isolation",
          "failed-send preserves text",
          "retry",
          "responsive overflow",
          "zero page errors",
          "legacy form risk review without confirmation link",
        ],
        runtime:
          "WSL Ubuntu Playwright Chromium (mobile emulation, not physical device)",
      },
      null,
      2,
    ),
  );
  console.log(
    "passed: service request, conversation, refresh, private note, retry and five viewport widths",
  );
} finally {
  await browser.close();
}
