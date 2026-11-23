import { chromium, expect } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

const [evidencePath, outputDir] = process.argv.slice(2);
if (!evidencePath || !outputDir) {
  throw new Error("Usage: node apps/web/tests/recovery-demo.mjs evidence.json output-dir");
}
const evidence = JSON.parse(readFileSync(evidencePath, "utf8"));
expect(evidence.before).toBe("UNKNOWN");
expect(evidence.after).toBe("SUCCEEDED");
expect(evidence.worker_before).not.toBe(evidence.worker_after);
expect(evidence.mysql_rows).toBe(1);
expect(evidence.recovered_application).toBe(evidence.lost_application);

const root = path.resolve(import.meta.dirname, "../../..");
const accounts = JSON.parse(readFileSync(path.join(root, ".runtime/accounts.json"), "utf8"));
const origin = "http://localhost:8780";
mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch();
const viewport = { width: 1280, height: 860 };
const context = await browser.newContext({
  viewport,
  locale: "zh-CN",
  timezoneId: "Asia/Singapore",
  recordVideo: { dir: outputDir, size: viewport },
});
let page;
try {
  const login = await context.request.post(origin + "/api/login", {
    headers: { Origin: origin },
    data: { name: "demo6", password: accounts.demo6, shop: "mall" },
  });
  expect(login.ok()).toBeTruthy();

  page = await context.newPage();
  await page.setContent(`<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <title>回执丢失后的恢复 · AfterCare Agent</title>
    <style>
      body{margin:0;background:#f4f0ea;color:#191817;font:24px system-ui,sans-serif}
      main{max-width:880px;margin:86px auto;padding:48px;background:#fff;border-radius:24px}
      h1{font-size:48px;margin:0 0 22px}p{line-height:1.6}
      ol{padding-left:34px}li{padding:8px 0;line-height:1.45}
      strong{color:#a03b05}small{color:#54504a}
    </style>
    <main><h1>商城已写入，回执丢失</h1>
      <p>真实故障测试在收到商城提交结果后断开连接，随后重启 AfterCare 服务。</p>
      <ol><li id="lost"></li><li id="restart"></li><li id="recovered"></li><li id="count"></li></ol>
      <small>下一画面为原操作在重启后的实际确认页。</small>
    </main></html>`);
  await page.locator("#lost").evaluate((el, value) => {
    el.textContent = "商城原申请 " + value + "，执行状态待核对";
  }, evidence.lost_application);
  await page.locator("#restart").evaluate((el, value) => {
    el.textContent = "服务进程 " + value[0] + " → " + value[1];
  }, [evidence.worker_before, evidence.worker_after]);
  await page.locator("#recovered").evaluate((el, value) => {
    el.textContent = "恢复后回查到同一申请 " + value;
  }, evidence.recovered_application);
  await page.locator("#count").evaluate((el, value) => {
    el.textContent = "MySQL 核对该订单的售后申请数为 " + value;
  }, evidence.mysql_rows);
  await page.waitForTimeout(6500); // Allow viewers to read the recorded evidence.

  await page.goto(origin + "/confirm/" + encodeURIComponent(evidence.action));
  await expect(page.getByRole("heading", { name: "售后申请已登记" })).toBeVisible();
  await expect(page.getByText(evidence.recovered_application, { exact: true }).first()).toBeVisible();
  await page.screenshot({ path: path.join(outputDir, "recovered-confirmation.png") });
  await page.waitForTimeout(5000);
} finally {
  const video = page?.video();
  await context.close();
  if (video) await video.saveAs(path.join(outputDir, "response-loss-recovery.webm"));
  await browser.close();
}
