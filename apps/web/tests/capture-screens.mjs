// Visual regression capture for the storefront redesign.
// Usage: node apps/web/tests/capture-screens.mjs <before|after> [--only=name,name]
// Orders, returns, the confirmation page, receipts and tickets are real records of a
// fresh experience member. Chat transcripts are scripted persisted events on an
// external-driver chat, so capturing never calls a model.
import { chromium } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../../..");
const origin = "http://localhost:8780";
const label = process.argv[2] || "after";
const only = process.argv
  .find((a) => a.startsWith("--only="))
  ?.slice(7)
  .split(",");
const out = path.join(root, "artifacts/screens/redesign", label);
const accounts = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);

const viewports = {
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
  mobile: {
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  },
};

function client(context) {
  let me;
  const headers = () => ({
    Origin: origin,
    "X-CSRF": me?.csrf ?? "",
    ...(me ? { "X-AfterCare-Context": me.context_tag } : {}),
  });
  const refresh = async () => {
    me = await (await context.request.get(origin + "/api/me")).json();
    return me;
  };
  const call = async (p, data) => {
    const r =
      data === undefined
        ? await context.request.get(origin + "/api/" + p, { headers: headers() })
        : await context.request.post(origin + "/api/" + p, {
            headers: headers(),
            data,
          });
    const body = await r.json();
    if (!r.ok()) throw new Error(p + " -> " + r.status() + " " + JSON.stringify(body));
    return body;
  };
  return { call, refresh, me: () => me };
}

async function visitor(browser, options) {
  const context = await browser.newContext({ ...options, locale: "zh-CN" });
  await context.request.post(origin + "/api/shopping/experience", {
    headers: { Origin: origin },
    data: {},
  });
  const api = client(context);
  await api.refresh();
  return { context, api };
}

async function buy(api, productId) {
  const product = await (
    await fetch(origin + "/api/catalog/" + productId)
  ).json();
  const variant = product.variants.find((v) => v.stock > 0);
  const preview = await api.call(
    "shopping/preview?" + new URLSearchParams({ sku: variant.sku, quantity: "1" }),
  );
  const receipt = await api.call("shopping/buy-now", {
    operation: crypto.randomUUID(),
    version: preview.version,
    sku: variant.sku,
    quantity: 1,
  });
  return { receipt, product, variant };
}

function persistChat(owner, title, events) {
  const script = `import sys,json
from aftercare.db import db,scope,emit
s=scope(sys.argv[1],'mall')
with db() as c:
    chat=c.execute("INSERT INTO chat(id,owner,shop,title,external_driver) VALUES(gen_random_uuid(),%s,'mall',%s,true) RETURNING id",(s.owner,sys.argv[2])).fetchone()['id']
    for kind,body in json.loads(sys.argv[3]):
        emit(c,s,kind,body,chat)
print(chat)`;
  return execFileSync(
    "uv",
    ["run", "--locked", "python", "-c", script, owner, title, JSON.stringify(events)],
    { cwd: root, encoding: "utf8" },
  ).trim();
}

const tool = (name, data, ms, args = {}) => [
  "tool",
  { name, job_id: "capture", arguments: args, ms, result: { ok: true, data, trace_id: "capture" } },
];

async function prepareFixtures(browser) {
  const { context, api } = await visitor(browser, viewports.desktop);
  const owner = api.me().owner;
  const bought = [];
  for (const id of [83000, 83001, 83004]) bought.push(await buy(api, id));
  const orders = (await api.call("shopping/orders?page=1&keyword=&state=all")).items;
  for (const o of orders.slice(1)) await api.call("shopping/pickup/" + o.order_ref, {});
  // The newest order stays 待自提; older ones complete so they become return-eligible.
  await api.call("shopping/pickup/" + orders[0].order_ref, {}).catch(() => {});
  const refreshed = (await api.call("shopping/orders?page=1&keyword=&state=all")).items;
  const details = await Promise.all(
    refreshed.map((o) => api.call("tools/get_order", { order_ref: o.order_ref })),
  );
  const lines = details.map((d) => ({ order: d, line: d.items[0] }));
  const [waiting, done, untouched] = lines;

  const quoteA = await api.call("tools/check_return_eligibility", {
    order_item_ref: waiting.line.order_item_ref,
  });
  const policies = await api.call("tools/search_after_sales_policy", {
    query: "退货申请 原因 整项数量 确认",
    order_item_ref: waiting.line.order_item_ref,
  });
  const actionA = await api.call("tools/prepare_return_application", {
    order_item_ref: waiting.line.order_item_ref,
    reason_code: "QUALITY",
    reason: "右侧耳机没有声音，更换音源后依旧",
  });

  const quoteB = await api.call("tools/check_return_eligibility", {
    order_item_ref: done.line.order_item_ref,
  });
  const actionB = await api.call("tools/prepare_return_application", {
    order_item_ref: done.line.order_item_ref,
    reason_code: "QUALITY",
    reason: "杯盖密封圈漏水",
  });
  const pending = await api.call("confirm/" + actionB.action_ref);
  await api.call("confirm/" + actionB.action_ref, {
    version: pending.version,
    hash: pending.hash,
    approve: true,
  });
  const committed = await api.call("tools/commit_return_application", {
    action_ref: actionB.action_ref,
  });
  const application = await api.call("tools/get_after_sales_application", {
    application_ref: committed.application,
  });

  const ticket = await api.call("tickets", {
    category: "REPAIR",
    description: "书包肩带缝线开裂，想咨询能否维修。",
    order_item_ref: untouched.line.order_item_ref,
  });
  await api.call("shopping/cart", { sku: bought[2].variant.sku, previous: 0, quantity: 2 });
  await api.call("shopping/cart", { sku: bought[1].variant.sku, previous: 0, quantity: 1 });

  const ask = "这副耳机右边没声音，换过音源也一样。请帮我办理整项退货。";
  const openingTools = [
    tool("get_order", waiting.order, 42, { order_ref: waiting.order.order_ref }),
    tool("check_return_eligibility", quoteA, 58, {
      order_item_ref: waiting.line.order_item_ref,
    }),
    tool("search_after_sales_policy", policies, 131, {
      order_item_ref: waiting.line.order_item_ref,
    }),
  ];
  const chatWaiting = persistChat(owner, "耳机右侧无声", [
    ["user", { message: ask }],
    ...openingTools,
    tool("prepare_return_application", actionA, 96, {
      order_item_ref: waiting.line.order_item_ref,
    }),
    [
      "assistant",
      {
        message:
          "已核对订单和退货条件，这件商品符合**整项退货**。\n\n我已生成退货方案，请在上方方案卡打开确认页，核对商品、数量和参考金额。**确认之前不会向商城提交任何申请。**",
      },
    ],
  ]);
  const chatDone = persistChat(owner, "保温杯漏水", [
    ["user", { message: "保温杯杯盖漏水，帮我退掉吧。" }],
    tool("get_order", done.order, 39, { order_ref: done.order.order_ref }),
    tool("check_return_eligibility", quoteB, 51, {
      order_item_ref: done.line.order_item_ref,
    }),
    tool("search_after_sales_policy", policies, 118, {
      order_item_ref: done.line.order_item_ref,
    }),
    tool("prepare_return_application", actionB, 88, {
      order_item_ref: done.line.order_item_ref,
    }),
    [
      "assistant",
      { message: "方案已生成，请核对后在确认页批准。批准前不会提交任何申请。" },
    ],
    tool("commit_return_application", committed, 212, {
      action_ref: actionB.action_ref,
    }),
    tool("get_after_sales_application", application, 44, {
      application_ref: committed.application,
    }),
    [
      "assistant",
      {
        message:
          "退货申请已登记。申请编号 **" +
          committed.application +
          "**，当前状态：待商家审核。申请登记不代表退款到账，后续进度可在售后记录查看。",
      },
    ],
  ]);
  const chatRunning = persistChat(owner, "耳机退货处理中", [
    ["user", { message: ask }],
    ...openingTools.slice(0, 2),
  ]);

  const ops = await browser.newContext({ ...viewports.desktop, locale: "zh-CN" });
  await context.storageState({ path: path.join(out, ".session.json") });
  await ops.close();
  await context.close();
  return {
    session: path.join(out, ".session.json"),
    productId: 83000,
    item: untouched.line.order_item_ref,
    actionWaiting: actionA.action_ref,
    actionDone: actionB.action_ref,
    chatWaiting,
    chatDone,
    chatRunning,
    application: committed.application,
    ticket: ticket.ticket_ref,
  };
}

async function shoot(page, file, report, name) {
  // Scroll through once so scroll-triggered reveals have played before the capture.
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 600) {
      scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 70));
    }
    scrollTo(0, 0);
  });
  await page.waitForTimeout(1500);
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement;
    return doc.scrollWidth - doc.clientWidth;
  });
  await page.screenshot({ path: file, fullPage: true });
  report.push({ name, overflow, url: page.url().replace(origin, "") });
}

async function run(browser, device, fixtures) {
  const dir = path.join(out, device);
  mkdirSync(dir, { recursive: true });
  const options = viewports[device];
  const report = [];
  const errors = [];
  const watch = (page) => {
    page.on("pageerror", (e) => errors.push({ url: page.url(), error: e.message }));
    page.setDefaultTimeout(20000);
    return page;
  };
  const enabled = (n) => !only || only.includes(n);

  const visit = async (page, n, url, after) => {
    if (!enabled(n)) return;
    await page.goto(origin + url);
    if (after) await after(page);
    await shoot(page, path.join(dir, n + ".png"), report, n);
  };
  const anon = await browser.newContext({ ...options, locale: "zh-CN" });
  const a = watch(await anon.newPage());
  await visit(a, "home", "/");
  await visit(a, "categories", "/categories");
  await visit(a, "product", "/products/" + fixtures.productId);
  await visit(a, "login", "/orders");
  await visit(a, "account-anonymous", "/account");
  await anon.close();

  const customer = await browser.newContext({
    ...options,
    locale: "zh-CN",
    storageState: fixtures.session,
  });
  const c = watch(await customer.newPage());
  const chatReady = (p) => p.locator(".chat-feed").waitFor({ state: "attached" });
  await visit(c, "chat-welcome", "/orders", async (p) => {
    await p.locator(".floating-help").click();
    await chatReady(p);
  });
  await visit(c, "chat-running", "/orders?chat=" + fixtures.chatRunning, chatReady);
  await visit(c, "chat-proposal", "/orders?chat=" + fixtures.chatWaiting, chatReady);
  await visit(c, "chat-receipt", "/orders?chat=" + fixtures.chatDone, chatReady);
  await visit(c, "confirm-waiting", "/confirm/" + fixtures.actionWaiting);
  await visit(c, "confirm-done", "/confirm/" + fixtures.actionDone);
  await visit(c, "returns-list", "/returns");
  await visit(c, "returns-tasks", "/returns?kind=tasks&status=all");
  await visit(c, "return-detail", "/returns?application=" + encodeURIComponent(fixtures.application));
  await visit(c, "return-apply", "/returns?apply=" + encodeURIComponent(fixtures.item));
  await visit(c, "orders", "/orders");
  await visit(c, "bag", "/bag");
  await visit(c, "account", "/account");
  await visit(c, "support", "/support");
  await visit(c, "support-ticket", "/support?ticket=" + fixtures.ticket);
  await visit(c, "support-new", "/support?category=REPAIR");
  await customer.close();

  const empty = await visitor(browser, options);
  const e = watch(await empty.context.newPage());
  await visit(e, "empty-bag", "/bag");
  await visit(e, "empty-orders", "/orders");
  await visit(e, "empty-returns", "/returns");
  await empty.context.close();

  const operator = await browser.newContext({ ...options, locale: "zh-CN" });
  const login = await operator.request.post(origin + "/api/login", {
    headers: { Origin: origin },
    data: { name: "operator", password: accounts.operator, shop: "mall" },
  });
  if (!login.ok()) throw new Error("operator login failed: " + login.status());
  const o = watch(await operator.newPage());
  const tab = (name) => async (p) => {
    await p.getByRole("button", { name, exact: true }).first().click();
  };
  await visit(o, "console-tickets", "/console");
  await visit(o, "console-ticket", "/console?ticket=" + fixtures.ticket);
  await visit(o, "console-events", "/console", tab("任务记录"));
  await visit(o, "console-reports", "/console", tab("评测报告"));
  await visit(o, "console-quality", "/console", tab("顾客反馈"));
  await operator.close();
  return { report, errors };
}

mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
try {
  const fixtures = await prepareFixtures(browser);
  const result = {};
  for (const device of Object.keys(viewports)) {
    result[device] = await run(browser, device, fixtures);
  }
  writeFileSync(path.join(out, "report.json"), JSON.stringify(result, null, 2));
  const overflowed = Object.entries(result).flatMap(([d, r]) =>
    r.report.filter((x) => x.overflow > 0).map((x) => d + "/" + x.name + ":" + x.overflow),
  );
  const errors = Object.values(result).flatMap((r) => r.errors);
  console.log(
    JSON.stringify({
      label,
      pages: Object.values(result).map((r) => r.report.length),
      overflowed,
      errors,
    }),
  );
} finally {
  await browser.close();
  try {
    execFileSync("rm", ["-f", path.join(out, ".session.json")]);
  } catch {}
}
