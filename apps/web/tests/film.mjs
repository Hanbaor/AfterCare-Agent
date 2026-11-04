/** Render evidence cards around live screen footage. Every receipt comes from a saved run. */
import { chromium } from "@playwright/test";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const root = path.resolve(import.meta.dirname, "../../.."),
  dir = path.join(root, ".runtime/film");
mkdirSync(dir, { recursive: true });
const read = (p) => readFileSync(path.join(root, p), "utf8");
const dsh = JSON.parse(read("artifacts/dsh-interoperability.json")),
  run = read("artifacts/critical-suite.txt");
const recovery = run.match(
  /dropped Java receipt (\d+) action ([\w-]+) worker (\d+) -> (\d+) mysql count (\d+)/,
);
if (!recovery) throw new Error("Missing recovery evidence");
const [$, receipt, action, before, after, total] = recovery;
const manifest = JSON.parse(read("data/manifests/demo.json"));
const cards = [
  [
    "商家售后工作区",
    "一次申请如何抵达商城",
    "Windows 浏览器连接 WSL2 上的 React 工作区。接下来的原速片段来自登录、选择明细、确认、提交和刷新后的回查。",
    "01-login.png",
    12,
  ],
  [
    "01  /  订单与身份",
    "订单号与商品项分开核对",
    "左侧是当前会员的候选订单，右侧展示选中订单的商品、SKU 和整项数量。关键词相同的两笔购买需要分别定位。",
    "02-workspace.png",
    21,
  ],
  [
    "02  /  政策证据",
    "条款跟随商店与规则版本",
    "两家演示商店共用十二篇政策模板。词法匹配和 512 维 BGE 检索各自召回，服务按 RRF 排序。可展开查看本次检索的正文。",
    "03-confirmation.png",
    20,
  ],
  [
    "03  /  本人批准",
    "网页记录了哪一份方案",
    "顾客核对整项数量、优惠后的金额、退货原因和版本。审批记录绑定所有者、版本、内容哈希与截止时间。MCP 不提供批准工具。",
    "03-confirmation.png",
    21,
  ],
  [
    "04  /  商城写入",
    "从已批准的行动到真实申请",
    "Bridge 在 MySQL 事务内检查归属和当前资格，写入申请、商品项映射和 operation。服务再回查商品项与申请编号。",
    "04-receipt.png",
    21,
  ],
  [
    "05  /  故障注入",
    "丢弃已经成功的 Java 回执",
    "测试代理先收到 Bridge 创建成功的 HTTP 响应，记录实际申请编号，然后关闭连接。工作区保留原行动的占用。",
    null,
    23,
    JSON.stringify(
      {
        application_id: receipt,
        action_id: action,
        observed_state: "UNKNOWN",
        evidence: "tests/test_recovery.py",
      },
      null,
      2,
    ),
  ],
  [
    "06  /  重启后的核对",
    "恢复原行动，检查业务库行数",
    "测试终止并重启项目进程。新的执行服务按原 operation 查询商城。断言同时核对恢复编号和 MySQL 中此订单的申请数。",
    null,
    23,
    JSON.stringify(
      {
        worker_pid_before: before,
        worker_pid_after: after,
        original_receipt: receipt,
        recovered_receipt: receipt,
        mysql_rows: Number(total),
      },
      null,
      2,
    ),
  ],
  [
    "07  /  更换 Host",
    "DSH 发现同一套工具",
    "官方 DSH runProfile 加载 MCP Client 插件。此互操作使用脚本驱动工具选择，真实调用同一 MCP 地址。",
    null,
    22,
    dsh.trace[0].tools.join("\n"),
  ],
  [
    "08  /  跨会话回查",
    "第二个 DSH 进程继续原案件",
    "测试用户核对同一可信确认接口，原方案被替代时提交被拒。第二个 DSH 进程取回已创建的申请，MySQL 断言只有一条。",
    null,
    23,
    JSON.stringify(
      {
        dsh: dsh.dsh,
        processes: dsh.trace.filter((t) => t.host_pid).map((t) => t.host_pid),
        action: dsh.action,
        application: dsh.application,
        tools: dsh.trace
          .filter((t) => t.tool)
          .slice(-4)
          .map((t) => t.tool),
      },
      null,
      2,
    ),
  ],
  [
    "09  /  人工处理",
    "操作员可以核对证据",
    "控制台读取持久化工单和任务事件。顾客会话无法进入。工单关闭只更新工单状态，需要核账的行动继续保留。",
    "05-console.png",
    20,
  ],
  [
    "10  /  数据与评测",
    "每一类数字都有来源",
    "业务初态取自本项目生成器。每个模型版本的冻结评测需要两轮、每轮 24 个任务。未运行的任务没有得分。",
    null,
    23,
    JSON.stringify(
      {
        members: manifest.members.count,
        skus: manifest.sku.count,
        orders: manifest.orders.count,
        order_items: manifest.items.count,
        seed_claims: manifest.seed_claims.count,
        dev_tasks: 24,
        holdout_tasks: 24,
        model_score: null,
      },
      null,
      2,
    ),
  ],
  [
    "11  /  重建与查证",
    "从仓库复跑关键路径",
    "锁文件、商城补丁、评测任务与源码一同版本管理。验收矩阵记录了证据路径、运行条件和未验证项。",
    null,
    23,
    "uv sync --locked\nuv run --locked aftercare up --backend mall\nuv run --locked aftercare seed --scenario demo --verify\nuv run --locked aftercare verify --suite critical\n\nREADME.md  ·  docs/ACCEPTANCE.md  ·  artifacts/",
  ],
];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const esc = (s) =>
  String(s).replace(
    /[&<>]/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c],
  );
for (const [
  i,
  [section, title, body, file, seconds, text],
] of cards.entries()) {
  const img = file
    ? "data:image/png;base64," +
      readFileSync(path.join(root, "artifacts/screens", file)).toString(
        "base64",
      )
    : null;
  await page.setContent(
    `<meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;background:#112f31;color:#eff6ed;font:22px/1.65 'Microsoft YaHei',sans-serif}header{padding:28px 48px;border-bottom:1px solid #426260;font-size:17px;color:#b9d7c2}main{display:grid;grid-template-columns:410px 1fr;gap:36px;padding:48px;height:590px}small{color:#b7d98b}h1{font-size:42px;line-height:1.25}p{font-size:23px;color:#d2e1da}img{width:100%;height:500px;object-fit:contain;background:#e9f1e9;border-radius:10px}pre{font:19px/1.6 monospace;white-space:pre-wrap;color:#21473a;background:#e9f1e9;margin:0;padding:28px;border-radius:10px;align-self:center}footer{padding:8px 48px;color:#a6c4b6;font-size:16px}</style><header>AfterCare　／　商城售后工程演示</header><main><div><small>${esc(section)}</small><h1>${esc(title)}</h1><p>${esc(body)}</p></div>${img ? `<img src="${img}">` : `<pre>${esc(text)}</pre>`}</main><footer>Ubuntu WSL2　·　本机运行证据　｜　${i + 1} / ${cards.length}</footer>`,
  );
  await page.screenshot({ path: path.join(dir, `card${i}.png`) });
}
writeFileSync(
  path.join(dir, "cards.json"),
  JSON.stringify(
    cards.map((c, i) => ({ file: "card" + i + ".png", seconds: c[4] })),
  ),
);
await browser.close();
