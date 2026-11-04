import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import path from "node:path";
const root = process.cwd();
const require = createRequire(path.join(root, "apps/web/package.json"));
const { chromium, expect } = require("@playwright/test");
const accounts = JSON.parse(
  readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"),
);
const browser = await chromium.launch();
const page = await browser.newPage();
async function login(name) {
  await page.getByLabel("账号", { exact: true }).fill(name);
  await page.getByLabel("密码", { exact: true }).fill(accounts[name]);
  await page.getByRole("button", { name: "登录", exact: true }).click();
}
try {
  await page.goto("http://localhost:8780/service");
  await login("demo1");
  await expect(
    page.getByRole("button", { name: /AC9001/ }).first(),
  ).toBeVisible();
  let caught;
  const intercepted = new Promise((r) => (caught = r));
  let release;
  const wait = new Promise((r) => (release = r));
  await page.route("**/api/tools/search_orders", async (route) => {
    const body = route.request().postDataJSON();
    if (body.keyword !== "AC900100") return route.continue();
    const response = await route.fetch();
    caught();
    await wait;
    await route.fulfill({ response });
  });
  await page.getByPlaceholder("输入商品名称或订单号").fill("AC900100");
  await page.getByRole("button", { name: "查询", exact: true }).click();
  await intercepted;
  await page.getByRole("button", { name: "退出" }).click();
  await login("demo2");
  await expect(
    page.getByRole("button", { name: /AC9002/ }).first(),
  ).toBeVisible();
  const delivered = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/tools/search_orders") &&
      r.request().postDataJSON().keyword === "AC900100",
  );
  release();
  await delivered;
  await expect(page.getByRole("button", { name: /AC9001/ })).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: /AC9002/ }).first(),
  ).toBeVisible();
  console.log(
    "passed · signed out A, signed in B, released A’s real HTTP response, verified only B orders remained",
  );
} finally {
  await browser.close();
}
