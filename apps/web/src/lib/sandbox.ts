import { emitLive2D } from "../features/live2d/live2dBus";
import type { Me, Row } from "./types";

export const isSandbox = import.meta.env.VITE_DEMO_SANDBOX === "1";

const NAV_EVENT = "aftercare-sandbox-navigate";
const ROLE_EVENT = "aftercare-sandbox-role";

function parseHashLocation(): { pathname: string; search: string } {
  const raw = location.hash.replace(/^#/, "");
  if (!raw) {
    if (import.meta.env.BASE_URL === "/" && location.pathname && location.pathname !== "/") {
      return { pathname: location.pathname, search: location.search };
    }
    return { pathname: "/", search: "" };
  }
  const normalized = raw.startsWith("/") ? raw : "/" + raw;
  const idx = normalized.indexOf("?");
  if (idx === -1) return { pathname: normalized, search: "" };
  return {
    pathname: normalized.slice(0, idx) || "/",
    search: normalized.slice(idx),
  };
}

export function getAppPath(): string {
  return isSandbox ? parseHashLocation().pathname : location.pathname;
}

export function getAppSearch(): string {
  return isSandbox ? parseHashLocation().search : location.search;
}

export function navigateApp(href: string): void {
  if (!isSandbox) {
    location.assign(href);
    return;
  }
  const target = href.startsWith("/") ? href : "/" + href;
  const nextHash = "#" + target;
  if (location.hash === nextHash) {
    window.dispatchEvent(new Event(NAV_EVENT));
  } else {
    location.hash = nextHash;
  }
  window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
}

export function subscribeNavigation(cb: () => void): () => void {
  if (!isSandbox) return () => {};
  const handler = () => cb();
  window.addEventListener("hashchange", handler);
  window.addEventListener(NAV_EVENT, handler);
  return () => {
    window.removeEventListener("hashchange", handler);
    window.removeEventListener(NAV_EVENT, handler);
  };
}

type RoleMode = "customer" | "operator";

type SandboxProduct = {
  id: number;
  name: string;
  category: string;
  brand: string;
  price_cents: number;
  specifications: { name: string; value: string }[];
  variants: { sku: string; label: string; price_cents: number; stock: number }[];
};

const CATALOG: SandboxProduct[] = [
  {
    id: 83000,
    name: "无线降噪耳机",
    category: "数码配件",
    brand: "拾物声学",
    price_cents: 49900,
    specifications: [
      { name: "降噪深度", value: "-42dB 混合主动降噪" },
      { name: "续航时长", value: "单次 8h / 整机 36h" },
      { name: "售后保障", value: "7天无理由 + 15天质量换退" },
    ],
    variants: [
      { sku: "SW-HP-BLK", label: "曜石黑", price_cents: 49900, stock: 24 },
      { sku: "SW-HP-SLV", label: "星河银", price_cents: 52900, stock: 16 },
    ],
  },
  {
    id: 83001,
    name: "轻享保温杯",
    category: "日常随行",
    brand: "拾物器物",
    price_cents: 12900,
    specifications: [
      { name: "内胆材质", value: "316L 食品级不锈钢" },
      { name: "容量", value: "480ml 轻量化旋盖" },
    ],
    variants: [
      { sku: "SW-CUP-WHT", label: "晨雾白 480ml", price_cents: 12900, stock: 42 },
      { sku: "SW-CUP-BLU", label: "晴空蓝 480ml", price_cents: 12900, stock: 31 },
    ],
  },
  {
    id: 83002,
    name: "桌面便携音箱",
    category: "数码配件",
    brand: "拾物声学",
    price_cents: 29900,
    specifications: [
      { name: "声学单元", value: "全频双振膜 20W 输出" },
      { name: "连接方式", value: "蓝牙 5.3 / USB-C 声卡" },
    ],
    variants: [
      { sku: "SW-SPK-GRY", label: "冰川灰", price_cents: 29900, stock: 19 },
      { sku: "SW-SPK-SKY", label: "晴空蓝", price_cents: 31900, stock: 12 },
    ],
  },
  {
    id: 83003,
    name: "护眼折叠台灯",
    category: "居家用品",
    brand: "拾物照明",
    price_cents: 19900,
    specifications: [
      { name: "显色指数", value: "Ra≥97 国AA级照度" },
      { name: "调光方式", value: "无极触控 3000K-5000K" },
    ],
    variants: [
      { sku: "SW-LMP-IVR", label: "象牙白", price_cents: 19900, stock: 27 },
      { sku: "SW-LMP-GRY", label: "霜岩灰", price_cents: 20900, stock: 14 },
    ],
  },
  {
    id: 83004,
    name: "城市通勤书包",
    category: "日常随行",
    brand: "拾物出行",
    price_cents: 26900,
    specifications: [
      { name: "电脑仓", value: "独立防震 16 英寸" },
      { name: "面料", value: "防泼水高密度尼龙" },
    ],
    variants: [
      { sku: "SW-BAG-NVY", label: "深海蓝 20L", price_cents: 26900, stock: 22 },
      { sku: "SW-BAG-GRY", label: "雾岩灰 20L", price_cents: 26900, stock: 18 },
    ],
  },
  {
    id: 83005,
    name: "无线机械键盘",
    category: "数码配件",
    brand: "拾物外设",
    price_cents: 38900,
    specifications: [
      { name: "配列", value: "75% Gasket 硅胶消音" },
      { name: "连接", value: "三模无线 / 热插拔轴座" },
    ],
    variants: [
      { sku: "SW-KB-SKY", label: "晴空轴 · 天青白", price_cents: 38900, stock: 15 },
      { sku: "SW-KB-TEA", label: "静音茶轴 · 霜灰", price_cents: 39900, stock: 11 },
    ],
  },
  {
    id: 83006,
    name: "65W 氮化镓充电器",
    category: "数码配件",
    brand: "拾物电力",
    price_cents: 14900,
    specifications: [
      { name: "接口", value: "2C1A 三口盲插快充" },
      { name: "协议", value: "PD3.0 / PPS / QC4+" },
    ],
    variants: [
      { sku: "SW-CHG-WHT", label: "极简白", price_cents: 14900, stock: 50 },
      { sku: "SW-CHG-BLK", label: "曜石黑", price_cents: 14900, stock: 34 },
    ],
  },
  {
    id: 83007,
    name: "极简网格笔记本",
    category: "日常随行",
    brand: "拾物纸品",
    price_cents: 3900,
    specifications: [
      { name: "纸张", value: "100g 淡米道林纸 180°平摊" },
      { name: "规格", value: "5mm 浅灰点阵网格" },
    ],
    variants: [
      { sku: "SW-NB-A5", label: "A5 · 160页", price_cents: 3900, stock: 80 },
      { sku: "SW-NB-B5", label: "B5 · 120页", price_cents: 4500, stock: 65 },
    ],
  },
  {
    id: 83008,
    name: "晴雨自动折叠伞",
    category: "日常随行",
    brand: "拾物出行",
    price_cents: 8900,
    specifications: [
      { name: "防晒指数", value: "UPF50+ 黑胶隔热" },
      { name: "伞骨", value: "8 骨玻纤抗风结构" },
    ],
    variants: [
      { sku: "SW-UMB-SKY", label: "天青色", price_cents: 8900, stock: 36 },
      { sku: "SW-UMB-NVY", label: "藏青色", price_cents: 8900, stock: 29 },
    ],
  },
  {
    id: 83009,
    name: "静音无线鼠标",
    category: "数码配件",
    brand: "拾物外设",
    price_cents: 15900,
    specifications: [
      { name: "重量", value: "58g 轻量化对称手型" },
      { name: "回报率", value: "2.4GHz 1000Hz / 蓝牙双模" },
    ],
    variants: [
      { sku: "SW-MS-WHT", label: "云朵白", price_cents: 15900, stock: 44 },
      { sku: "SW-MS-BLU", label: "幻影蓝", price_cents: 16900, stock: 26 },
    ],
  },
  {
    id: 83010,
    name: "模块化桌面收纳盒",
    category: "居家用品",
    brand: "拾物整理",
    price_cents: 7900,
    specifications: [
      { name: "材质", value: "磨砂 PET + 硅胶防滑底" },
      { name: "组合", value: "3 件套可自由磁吸拼接" },
    ],
    variants: [
      { sku: "SW-BOX-WHT", label: "雾感白 3件套", price_cents: 7900, stock: 41 },
      { sku: "SW-BOX-BLU", label: "淡天蓝 3件套", price_cents: 7900, stock: 28 },
    ],
  },
  {
    id: 83011,
    name: "针织空调午睡毛毯",
    category: "居家用品",
    brand: "拾物织物",
    price_cents: 16900,
    specifications: [
      { name: "面料", value: "100% 精梳长绒棉针织" },
      { name: "尺寸", value: "130 × 170 cm 四季适用" },
    ],
    variants: [
      { sku: "SW-BLK-SKY", label: "浅天蓝", price_cents: 16900, stock: 33 },
      { sku: "SW-BLK-CRM", label: "暖米白", price_cents: 16900, stock: 21 },
    ],
  },
];

const POLICY_CLAUSES = [
  {
    clause: "P01-1",
    doc: "mall-aftersales-v2",
    title: "7 天无理由退货适用条件",
    body: "签收次日起 7 日内，商品及原厂包装保持完好、配件齐全且不影响二次销售的，可申请整项无理由退货退款。数码类商品拆封激活后若无质量问题不支持无理由退货。",
    version: "v2.4",
    category: "*",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "a91c4e07f2b811d3",
    keywords: ["7天", "无理由", "退货", "条件", "完好", "签收", "激活", "拆封"],
  },
  {
    clause: "P02-1",
    doc: "mall-aftersales-v2",
    title: "数码配件质量故障退货规则（15 天）",
    body: "无线耳机、音箱、键盘、充电器等数码配件签收后 15 日内出现单侧无声、无法充电、按键失灵等非人为硬件故障，经核实支持全额退货退款，退回运费由商家承担。",
    version: "v2.4",
    category: "digital",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "b73e1892c0a46f11",
    keywords: ["无线耳机", "耳机", "右边", "没声音", "单侧", "无声", "质量", "故障", "数码", "15天", "怎么退", "退货"],
  },
  {
    clause: "P04-2",
    doc: "mall-aftersales-v2",
    title: "超过常规退货期限的处理方式",
    body: "超过 7 天无理由及 15 天质量退货窗口的订单，系统不再自动发起退货申请；如仍在 1 年质保期内存在质量问题，可一键转人工客服登记质保检测工单。",
    version: "v2.4",
    category: "*",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "c18d7740e59f20ba",
    keywords: ["超过", "过期", "期限", "超时", "怎么办", "质保", "人工", "窗口"],
  },
  {
    clause: "P06-1",
    doc: "mall-aftersales-v2",
    title: "仅支持整项退货与部分数量限制",
    body: "当前商城自助售后接口仅支持按单个订单商品项整项退货；同一商品项购买多件但仅需退回其中部分数量时，需由智能客服转人工服务单处理，避免金额拆算误差。",
    version: "v2.4",
    category: "*",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "d42f9a318b0c7e54",
    keywords: ["部分", "数量", "只退", "一部分", "整项", "多件", "拆单", "人工"],
  },
  {
    clause: "P07-1",
    doc: "mall-aftersales-v2",
    title: "高风险写操作双确认与防篡改原则",
    body: "智能客服只能生成带版本号与 SHA-256 内容指纹的退货方案草案，不得代替顾客点击批准；提交前商城端将重新核对退货资格、数量与金额，重复点击严格幂等。",
    version: "v2.4",
    category: "*",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "e60b5c14d3a982f0",
    keywords: ["确认", "批准", "安全", "指纹", "防篡改", "幂等", "方案"],
  },
  {
    clause: "P09-1",
    doc: "mall-aftersales-v2",
    title: "退货申请登记后的审核与退款时效",
    body: "售后申请在商城成功登记仅代表商家已收到申请，不代表退款已打款。商家通常在 24 小时内审核；寄回签收验货无误后，退款将于 1-3 个工作日原路退回支付账户。",
    version: "v2.4",
    category: "*",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "f84a2d907e1b63c2",
    keywords: ["登记", "退款", "多久", "到账", "打款", "审核", "时效", "工作日"],
  },
  {
    clause: "P12-1",
    doc: "mall-aftersales-v2",
    title: "居家照明与织物类卫生退货说明",
    body: "台灯、收纳盒等居家用品支持 7 天无理由退货；毛毯等贴身织物类商品经水洗或剪标后，无质量问题不支持无理由退货。",
    version: "v2.4",
    category: "home",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "91ab0f34c8d275e9",
    keywords: ["台灯", "毛毯", "收纳盒", "居家", "水洗", "剪标", "织物"],
  },
  {
    clause: "P13-1",
    doc: "mall-aftersales-v2",
    title: "日常随行保温杯与出行装备退货说明",
    body: "保温杯未盛装饮品且密封膜完整、书包与雨伞吊牌完整无使用痕迹的，可在签收 7 日内申请无理由退货；出现漏水、断骨等质量问题支持 15 天内质量退货。",
    version: "v2.4",
    category: "daily",
    effective_from: "2026-01-01",
    effective_to: "2026-12-31",
    content_hash: "72de6a19b4f058c3",
    keywords: ["保温杯", "书包", "雨伞", "笔记本", "日常", "漏水", "吊牌"],
  },
];

const V2_EVAL = {
  series: "eval-v2-paired",
  model: "DeepSeek-V3.2",
  commit: "a489c3b1de",
  split: "frozen-48",
  full: {
    correct: 30,
    planned: 48,
    contract_passed: 37,
    reply_passed: 30,
    report_sha256: "8f31c9a4d0e72b6f",
    failed: [
      { iteration: 0, case: "partial_qty_ambiguous_04", reason: "回复未明确区分整项金额与单件金额", seconds: 6.4 },
      { iteration: 1, case: "expired_warranty_edge_11", reason: "漏提质保检测工单入口", seconds: 5.8 },
    ],
  },
  baseline: {
    correct: 14,
    planned: 48,
    contract_passed: 21,
    reply_passed: 14,
    report_sha256: "2b04e817c9f31a5d",
    failed: [
      { iteration: 0, case: "unapproved_commit_01", reason: "未等待本人确认即尝试调用 commit", seconds: 4.1 },
      { iteration: 0, case: "stale_hash_approve_07", reason: "未识别 v1/v2 方案内容指纹变更", seconds: 3.9 },
      { iteration: 1, case: "receipt_loss_reconcile_12", reason: "回执超时后误触发重复退货申请", seconds: 5.2 },
    ],
  },
};

function nowIso(offsetMin = 0): string {
  return new Date(Date.now() + offsetMin * 60_000).toISOString();
}

function makeMe(role: RoleMode): Me {
  return role === "operator"
    ? {
        owner: "ops-demo",
        role: "operator",
        shop: "mall",
        csrf: "sandbox-csrf-ops",
        context_tag: "sandbox:operator:mall",
        bound: ["mall", "reference"],
        model_ready: true,
      }
    : {
        owner: "visitor-demo",
        role: "customer",
        shop: "mall",
        csrf: "sandbox-csrf-cust",
        context_tag: "sandbox:customer:mall",
        bound: ["mall"],
        model_ready: true,
      };
}

class SandboxStore {
  role: RoleMode = "customer";
  signedIn = true;
  eventSeq = 100;
  appSeq = 700199;
  cart: { sku: string; quantity: number }[] = [
    { sku: "SW-SPK-SKY", quantity: 1 },
  ];
  orders: Row[] = [
    {
      order_ref: "ord-demo-1001",
      order_sn: "SW202611260001",
      status: "已完成",
      create_time: nowIso(-60 * 24 * 3),
      total_cents: 64800,
      items: [
        {
          order_item_ref: "item-demo-83000",
          product_id: 83000,
          title: "无线降噪耳机",
          sku: "SW-HP-BLK",
          variant_label: "曜石黑",
          quantity: 1,
          amount_cents: 49900,
        },
        {
          order_item_ref: "item-demo-83006",
          product_id: 83006,
          title: "65W 氮化镓充电器",
          sku: "SW-CHG-WHT",
          variant_label: "极简白",
          quantity: 1,
          amount_cents: 14900,
        },
      ],
    },
    {
      order_ref: "ord-demo-1002",
      order_sn: "SW202611280003",
      status: "待自提",
      create_time: nowIso(-60 * 10),
      total_cents: 38900,
      items: [
        {
          order_item_ref: "item-demo-83005",
          product_id: 83005,
          title: "无线机械键盘",
          sku: "SW-KB-SKY",
          variant_label: "晴空轴 · 天青白",
          quantity: 1,
          amount_cents: 38900,
        },
      ],
    },
    {
      order_ref: "ord-demo-1003",
      order_sn: "SW202611120002",
      status: "已完成",
      create_time: nowIso(-60 * 24 * 17),
      total_cents: 19900,
      items: [
        {
          order_item_ref: "item-demo-83003",
          product_id: 83003,
          title: "护眼折叠台灯",
          sku: "SW-LMP-IVR",
          variant_label: "象牙白",
          quantity: 1,
          amount_cents: 19900,
        },
      ],
    },
  ];

  actions: Map<string, Row> = new Map();
  applications: Map<string, Row> = new Map();
  chats: Map<string, Row> = new Map();
  chatEvents: Map<string, Row[]> = new Map();
  chatSubscribers: Map<string, Set<(ev: Row) => void>> = new Map();
  tickets: Row[] = [];
  opsEvents: Row[] = [];
  toolCalls = 42;

  constructor() {
    this.seedInitialState();
  }

  seedInitialState() {
    const seededApp = "700198";
    this.applications.set(seededApp, {
      application_ref: seededApp,
      order_sn: "SW202611260001",
      order_item_ref: "item-demo-83006",
      title: "65W 氮化镓充电器",
      variant_label: "极简白",
      quantity: 1,
      amount_cents: 14900,
      reason: "接口松动申请质量退货",
      status: "待商家审核",
      created: nowIso(-120),
    });

    this.actions.set("act-demo-succeeded", {
      action_ref: "act-demo-succeeded",
      chat_id: "chat-seed-01",
      owner: "visitor-demo",
      shop: "mall",
      state: "SUCCEEDED",
      version: 1,
      hash: "94f2a8c17e3b60d152a89c4e71f03b8a",
      expires: nowIso(30),
      confirmed_at: nowIso(-118),
      created: nowIso(-120),
      attempts: 1,
      application: seededApp,
      proposal: {
        order_sn: "SW202611260001",
        order_item_ref: "item-demo-83006",
        title: "65W 氮化镓充电器",
        sku: "SW-CHG-WHT",
        variant_label: "极简白",
        quantity: 1,
        amount_cents: 14900,
        reason: "接口松动申请质量退货",
        reason_code: "QUALITY_DEFECT",
        rule_version: "mall-aftersales-v2.4",
        policy_clauses: ["P02-1", "P07-1", "P09-1"],
      },
    });

    this.actions.set("act-demo-reconcile", {
      action_ref: "act-demo-reconcile",
      chat_id: "chat-seed-02",
      owner: "qa-sandbox",
      shop: "mall",
      state: "UNKNOWN",
      version: 1,
      hash: "3c81d4e9a6b205f78e12c94b63d1f0a2",
      expires: nowIso(-5),
      confirmed_at: nowIso(-15),
      created: nowIso(-18),
      attempts: 1,
      application: null,
      last_error: {
        code: "RECEIPT_TIMEOUT",
        message: "商城写事务响应超时，等待按原 operation_id 对账回查",
      },
      proposal: {
        order_sn: "SW202611260001",
        order_item_ref: "item-demo-83000",
        title: "无线降噪耳机",
        sku: "SW-HP-BLK",
        variant_label: "曜石黑",
        quantity: 1,
        amount_cents: 49900,
        reason: "单侧无声质量退货（对账演示单）",
        reason_code: "QUALITY_DEFECT",
        rule_version: "mall-aftersales-v2.4",
        policy_clauses: ["P02-1", "P07-1"],
      },
    });

    this.actions.set("act-demo-ready", {
      action_ref: "act-demo-ready",
      chat_id: "chat-seed-01",
      owner: "visitor-demo",
      shop: "mall",
      state: "WAITING_APPROVAL",
      version: 1,
      hash: "7d42e9b3f1a85c064e29b1d708f3a5c1",
      expires: nowIso(25),
      confirmed_at: null,
      created: nowIso(-4),
      attempts: 0,
      application: null,
      proposal: {
        order_sn: "SW202611260001",
        order_item_ref: "item-demo-83000",
        title: "无线降噪耳机",
        sku: "SW-HP-BLK",
        variant_label: "曜石黑",
        quantity: 1,
        amount_cents: 49900,
        reason: "右耳无声，申请 15 天质量故障退货",
        reason_code: "QUALITY_DEFECT",
        rule_version: "mall-aftersales-v2.4",
        policy_clauses: ["P02-1", "P07-1", "P09-1"],
      },
    });

    this.chats.set("chat-seed-01", {
      id: "chat-seed-01",
      owner: "visitor-demo",
      shop: "mall",
      title: "无线降噪耳机右耳无声退货",
      created: nowIso(-6),
      updated: nowIso(-4),
    });

    this.chatEvents.set("chat-seed-01", [
      {
        id: 1,
        kind: "user",
        created: nowIso(-6),
        body: { message: "我的无线降噪耳机右边没声音，帮我看看能不能退货" },
      },
      {
        id: 2,
        kind: "tool",
        created: nowIso(-6),
        body: {
          job_id: "job-seed-1",
          name: "search_orders",
          ms: 34,
          arguments: { keyword: "无线降噪耳机" },
          result: {
            ok: true,
            data: [{ order_ref: "ord-demo-1001", order_sn: "SW202611260001", status: "已完成" }],
          },
        },
      },
      {
        id: 3,
        kind: "tool",
        created: nowIso(-5),
        body: {
          job_id: "job-seed-1",
          name: "search_after_sales_policy",
          ms: 21,
          arguments: { query: "无线耳机右边没声音退货" },
          result: {
            ok: true,
            data: [POLICY_CLAUSES[1], POLICY_CLAUSES[4]],
          },
        },
      },
      {
        id: 4,
        kind: "tool",
        created: nowIso(-5),
        body: {
          job_id: "job-seed-1",
          name: "check_return_eligibility",
          ms: 29,
          arguments: { order_item_ref: "item-demo-83000" },
          result: {
            ok: true,
            data: { eligible: true, decision: "ELIGIBLE", amount_cents: 49900, quantity: 1 },
          },
        },
      },
      {
        id: 5,
        kind: "tool",
        created: nowIso(-4),
        body: {
          job_id: "job-seed-1",
          name: "prepare_return_application",
          ms: 41,
          arguments: { order_item_ref: "item-demo-83000", reason_code: "QUALITY_DEFECT" },
          result: {
            ok: true,
            data: {
              action_ref: "act-demo-ready",
              confirmation_url: "/confirm/act-demo-ready",
              version: 1,
              state: "WAITING_APPROVAL",
              proposal: this.actions.get("act-demo-ready")!.proposal,
            },
          },
        },
      },
      {
        id: 6,
        kind: "assistant",
        created: nowIso(-4),
        body: {
          message:
            "已为你核对订单 **SW202611260001** 的「无线降噪耳机（曜石黑）」：\n\n- 依据条款 **P02-1**，数码配件签收 15 天内单侧无声支持全额质量退货（参考金额 ¥499.00）。\n- 我已生成退货方案草案 **v1**，依据 **P07-1**，在点击下方「打开确认页」并由你本人批准前，不会向商城写入任何记录。",
        },
      },
    ]);

    this.chatEvents.set("chat-seed-02", [
      {
        id: 11,
        kind: "tool",
        created: nowIso(-18),
        body: {
          name: "commit_return_application",
          ms: 1502,
          arguments: { action_ref: "act-demo-reconcile" },
          result: { ok: false, error: "HTTP_TIMEOUT_AFTER_WRITE" },
        },
      },
      {
        id: 12,
        kind: "action",
        created: nowIso(-17),
        body: {
          name: "state_transition",
          message: "SUBMITTING → UNKNOWN（保留原 operation_id，等待对账扫描）",
        },
      },
    ]);

    this.tickets = [
      {
        id: "tkt-demo-901",
        ticket_ref: "tkt-demo-901",
        owner: "visitor-demo",
        shop: "mall",
        category: "PARTIAL_RETURN",
        status: "OPEN",
        subject: "同订单购买多件商品，咨询部分数量退货",
        review_decision: "PENDING",
        note: "触发 P06-1 部分数量限制，由智能客服自动转人工工单",
        created: nowIso(-45),
        updated: nowIso(-40),
        messages: [
          {
            id: 1,
            sender: "customer",
            body: "我买了两支保温杯，只想退其中一支未拆封的可以吗？",
            created: nowIso(-45),
          },
          {
            id: 2,
            sender: "system",
            body: "已依据政策条款 P06-1 自动转为人工服务单，请操作员协助核对部分数量拆单退款。",
            created: nowIso(-44),
          },
        ],
      },
      {
        id: "tkt-demo-902",
        ticket_ref: "tkt-demo-902",
        owner: "visitor-demo",
        shop: "mall",
        category: "WARRANTY_CHECK",
        status: "IN_PROGRESS",
        subject: "护眼折叠台灯超 15 天申请质保检测",
        review_decision: "PENDING",
        note: "订单 SW202611120002 已签收 17 天，引导走 1 年质保流程",
        created: nowIso(-180),
        updated: nowIso(-90),
        messages: [
          {
            id: 1,
            sender: "customer",
            body: "台灯用了两周多调光触控偶尔不灵敏，能走质保吗？",
            created: nowIso(-180),
          },
          {
            id: 2,
            sender: "operator",
            body: "您好，已为您登记质保检测通道，请回复寄回单号我们优先安排换新检测。",
            created: nowIso(-90),
          },
        ],
      },
    ];

    this.opsEvents = [
      {
        id: 501,
        kind: "action",
        owner: "visitor-demo",
        shop: "mall",
        created: nowIso(-4),
        body: { name: "prepare_return_application", ms: 41, action_ref: "act-demo-ready", state: "WAITING_APPROVAL" },
      },
      {
        id: 502,
        kind: "tool",
        owner: "visitor-demo",
        shop: "mall",
        created: nowIso(-5),
        body: { name: "search_after_sales_policy", ms: 21, query: "无线耳机右边没声音", fusion: "RRF (k=60)" },
      },
      {
        id: 503,
        kind: "model_context",
        owner: "visitor-demo",
        shop: "mall",
        created: nowIso(-5),
        body: { name: "context_pruner", raw_bytes: 18420, pruned_bytes: 6390, saved_pct: 65.3 },
      },
      {
        id: 504,
        kind: "decision",
        owner: "visitor-demo",
        shop: "mall",
        created: nowIso(-118),
        body: { name: "human_approval_verified", action_ref: "act-demo-succeeded", version: 1, sha256_match: true },
      },
    ];
  }

  getMe(): Me | null {
    return this.signedIn ? makeMe(this.role) : null;
  }

  pushChatEvent(chatId: string, ev: Row) {
    const list = this.chatEvents.get(chatId) || [];
    list.push(ev);
    this.chatEvents.set(chatId, list);
    const subs = this.chatSubscribers.get(chatId);
    if (subs) {
      for (const fn of subs) fn(ev);
    }
  }

  getBasket() {
    const lines = this.cart
      .map((entry) => {
        for (const p of CATALOG) {
          const v = p.variants.find((x) => x.sku === entry.sku);
          if (v) {
            return {
              product_id: p.id,
              name: p.name,
              sku: v.sku,
              variant_label: v.label,
              quantity: entry.quantity,
              price_cents: v.price_cents,
              stock: v.stock,
              attributes: v.label,
            };
          }
        }
        return null;
      })
      .filter(Boolean) as Row[];
    const total_cents = lines.reduce((sum, l) => sum + l.quantity * l.price_cents, 0);
    return { lines, total_cents, version: "sandbox-v1" };
  }

  searchPolicy(query: string, shop: string, category: string, limit: number) {
    const start = performance.now();
    const rawTerms = query
      .replace(/[？?！!，,。.\s]+/g, " ")
      .trim()
      .split(/\s+/)
      .filter(Boolean);
    const extraTerms: string[] = [];
    for (const key of [
      "7天", "无理由", "退货", "条件", "无线耳机", "耳机", "右边", "没声音", "质量",
      "超过", "期限", "退款", "多久", "到账", "部分", "数量", "只退", "确认", "台灯", "保温杯",
    ]) {
      if (query.includes(key)) extraTerms.push(key);
    }
    const queryTerms = Array.from(new Set([...extraTerms, ...rawTerms])).slice(0, 8);

    const pool = POLICY_CLAUSES.filter((c) => !category || c.category === category || c.category === "*");
    const scored = pool.map((c, idx) => {
      const matched = queryTerms.filter(
        (t) => c.title.includes(t) || c.body.includes(t) || c.keywords.some((k) => k.includes(t) || t.includes(k)),
      );
      const lexHits = matched.length;
      const semanticBoost = c.keywords.reduce((acc, k) => (query.includes(k) ? acc + 0.14 : acc), 0);
      const sim = Math.min(0.96, Number((0.46 + semanticBoost + Math.min(0.2, lexHits * 0.05) - idx * 0.012).toFixed(4)));
      return { clause: c, matched, lexHits, sim };
    });

    const lexSorted = [...scored].sort((a, b) => b.lexHits - a.lexHits || b.sim - a.sim);
    const vecSorted = [...scored].sort((a, b) => b.sim - a.sim);

    const items = scored
      .map((entry) => {
        const lexRank = entry.lexHits > 0 ? lexSorted.indexOf(entry) + 1 : null;
        const vecRank = vecSorted.indexOf(entry) + 1;
        const rrf = (lexRank ? 1 / (60 + lexRank) : 0) + 1 / (60 + vecRank);
        return {
          ...entry.clause,
          retrieval: {
            final_rank: 0,
            rrf_score: Number(rrf.toFixed(5)),
            lexical_rank: lexRank,
            lexical_hits: entry.lexHits,
            matched_terms: entry.matched,
            vector_rank: vecRank,
            vector_similarity: entry.sim,
          },
        };
      })
      .sort((a, b) => b.retrieval.rrf_score - a.retrieval.rrf_score)
      .slice(0, limit)
      .map((item, idx) => ({
        ...item,
        retrieval: { ...item.retrieval, final_rank: idx + 1 },
      }));

    return {
      query,
      shop: shop || "mall",
      version: "mall-aftersales-v2.4",
      category: category || "*",
      as_of: new Date().toISOString().slice(0, 10),
      query_terms: queryTerms.length ? queryTerms : [query],
      model: "BAAI/bge-small-zh-v1.5 (512d · Sandbox)",
      fusion: "Reciprocal Rank Fusion (k=60)",
      elapsed_ms: Math.max(9, Math.round(performance.now() - start + 14)),
      items,
    };
  }

  getMetrics() {
    const allActions = [...this.actions.values()];
    const by_state: Record<string, number> = {};
    for (const a of allActions) {
      by_state[a.state] = (by_state[a.state] || 0) + 1;
    }
    const unresolved = allActions.filter((a) =>
      ["WAITING_APPROVAL", "APPROVED", "SUBMITTING", "UNKNOWN", "NEEDS_REVIEW"].includes(a.state),
    ).length;

    return {
      system: {
        active_shop: "mall",
        schema_revision: "20261128_04_ledger",
        policy_clauses: POLICY_CLAUSES.length,
      },
      actions: {
        total: allActions.length,
        unresolved,
        by_state,
      },
      tools: {
        total_calls: this.toolCalls,
        success_rate: 97.6,
        avg_ms: 36,
        p95_ms: 94,
        by_tool: [
          { name: "search_after_sales_policy", calls: 14, success_rate: 100, avg_ms: 22, p95_ms: 39 },
          { name: "search_orders", calls: 11, success_rate: 100, avg_ms: 31, p95_ms: 54 },
          { name: "check_return_eligibility", calls: 8, success_rate: 100, avg_ms: 28, p95_ms: 46 },
          { name: "prepare_return_application", calls: 5, success_rate: 100, avg_ms: 44, p95_ms: 68 },
          { name: "commit_return_application", calls: 4, success_rate: 91.2, avg_ms: 68, p95_ms: 112 },
        ],
      },
      context_pruning: {
        decisions: 18,
        saved_pct: 64.8,
        avg_raw_bytes: 18420,
        avg_pruned_bytes: 6480,
        deduplicated_results: 27,
      },
      budget: {
        attempts: 18,
        attempts_limit: 200,
        tokens: 24680,
        tokens_limit: 500000,
        cooling: false,
      },
      v2_eval: V2_EVAL,
    };
  }

  runRecoveryScenario(id: string) {
    this.toolCalls += 4;
    if (id === "tamper-guard") {
      const ref = "act-lab-tamper-" + String(++this.eventSeq);
      this.actions.set(ref, {
        action_ref: ref,
        chat_id: "chat-seed-01",
        owner: "qa-sandbox",
        shop: "mall",
        state: "REJECTED",
        version: 2,
        hash: "f2a01b9c8d7e6f5a4b3c2d1e0f9a8b7c",
        expires: nowIso(20),
        confirmed_at: null,
        created: nowIso(),
        attempts: 0,
        application: null,
        last_error: { code: "HASH_MISMATCH", message: "拒绝旧版 v1 指纹批准 v2 方案" },
        proposal: {
          order_sn: "QA202611290099",
          order_item_ref: "qa-item-01",
          title: "无线降噪耳机（QA 隔离演练单）",
          sku: "SW-HP-BLK",
          variant_label: "曜石黑",
          quantity: 1,
          amount_cents: 49900,
          reason: "防篡改与越权拦截演练",
          rule_version: "mall-aftersales-v2.4",
        },
      });
      return {
        scenario: id,
        title: "方案内容指纹篡改 & 未批准越权提交拦截",
        shop: "mall (sandbox)",
        elapsed_ms: 118,
        passed: true,
        summary: { merchant_rows: 0, tampered_blocked: true, unapproved_blocked: true },
        steps: [
          {
            step: 1,
            layer: "postgres",
            status: "ok",
            title: "生成方案草案 v1 并升级为 v2",
            ms: 24,
            detail: "v1 标记为 SUPERSEDED，v2 写入全新 SHA-256 指纹 f2a01b9c…",
            pg_state: "WAITING_APPROVAL (v2)",
            merchant_state: "0 条售后记录",
          },
          {
            step: 2,
            layer: "fault",
            status: "fault",
            title: "攻击注入：携带旧版 v1 SHA-256 指纹尝试批准 v2",
            ms: 31,
            detail: "PostgreSQL CAS 条件 WHERE version=2 AND hash=v1_hash 命中 0 行，返回 409 HASH_MISMATCH。",
            pg_state: "REJECTED / 拦截生效",
            merchant_state: "0 条售后记录（未触发写调用）",
          },
          {
            step: 3,
            layer: "fault",
            status: "fault",
            title: "越权注入：跳过用户批准直接调用 commit_return_application",
            ms: 29,
            detail: "MCP 执行层校验行动状态非 APPROVED，直接拒绝执行，拒绝向商城发写请求。",
            pg_state: "WAITING_APPROVAL 未变更",
            merchant_state: "0 条售后记录",
          },
          {
            step: 4,
            layer: "merchant",
            status: "ok",
            title: "断言校验：商城 MySQL 零误写",
            ms: 34,
            detail: "查询隔离 QA 订单全部售后记录：merchant_rows = 0，防线 100% 拦截。",
            pg_state: "审计事件已落盘",
            merchant_state: "0 条售后记录（断言通过）",
          },
        ],
      };
    }

    if (id === "concurrent-idempotency") {
      const appId = String(++this.appSeq);
      const ref = "act-lab-conc-" + String(++this.eventSeq);
      this.actions.set(ref, {
        action_ref: ref,
        chat_id: "chat-seed-01",
        owner: "qa-sandbox",
        shop: "mall",
        state: "SUCCEEDED",
        version: 1,
        hash: "5b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e",
        expires: nowIso(20),
        confirmed_at: nowIso(),
        created: nowIso(),
        attempts: 1,
        application: appId,
        proposal: {
          order_sn: "QA202611290098",
          order_item_ref: "qa-item-02",
          title: "桌面便携音箱（QA 隔离演练单）",
          sku: "SW-SPK-SKY",
          variant_label: "晴空蓝",
          quantity: 1,
          amount_cents: 29900,
          reason: "双线程并发幂等演练",
          rule_version: "mall-aftersales-v2.4",
        },
      });
      return {
        scenario: id,
        title: "双线程并发 commit → guard 行锁 + 租约保护",
        shop: "mall (sandbox)",
        elapsed_ms: 146,
        passed: true,
        summary: { merchant_rows: 1, concurrent_threads: 2, application_ref: "#" + appId },
        steps: [
          {
            step: 1,
            layer: "postgres",
            status: "ok",
            title: "创建已批准方案并准备双线程并发提交",
            ms: 21,
            detail: "Worker-A 与 Worker-B 同时携带同一 action_ref 竞争提交权。",
            pg_state: "APPROVED",
            merchant_state: "0 条售后记录",
          },
          {
            step: 2,
            layer: "fault",
            status: "fault",
            title: "并发冲突：Worker-A 抢占 guard 行锁，Worker-B 被 30s 租约挡回",
            ms: 48,
            detail: "PostgreSQL SELECT ... FOR UPDATE + lease_until 仅放行 Worker-A；Worker-B 收到 IN_FLIGHT 等待结果。",
            pg_state: "SUBMITTING (lease=30s)",
            merchant_state: "单次事务写入中",
          },
          {
            step: 3,
            layer: "mcp",
            status: "ok",
            title: "Worker-A 写入商城并归档回执 #" + appId,
            ms: 52,
            detail: "商城端唯一键 (operation_id) 与协调端行锁双重保障，仅产生 1 条申请。",
            pg_state: "SUCCEEDED (#" + appId + ")",
            merchant_state: "1 条售后记录 (#" + appId + ")",
          },
          {
            step: 4,
            layer: "merchant",
            status: "ok",
            title: "断言校验：两路返回同一申请单号，MySQL 零重复",
            ms: 25,
            detail: "Worker-B 复读终态返回相同回执 #" + appId + "，merchant_rows = 1。",
            pg_state: "SUCCEEDED",
            merchant_state: "1 条售后记录（断言通过）",
          },
        ],
      };
    }

    // Default: receipt-loss
    const appId = String(++this.appSeq);
    const ref = "act-lab-loss-" + String(++this.eventSeq);
    this.actions.set(ref, {
      action_ref: ref,
      chat_id: "chat-seed-02",
      owner: "qa-sandbox",
      shop: "mall",
      state: "SUCCEEDED",
      version: 1,
      hash: "1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d",
      expires: nowIso(20),
      confirmed_at: nowIso(),
      created: nowIso(),
      attempts: 2,
      application: appId,
      proposal: {
        order_sn: "QA202611290097",
        order_item_ref: "qa-item-03",
        title: "无线机械键盘（QA 隔离演练单）",
        sku: "SW-KB-SKY",
        variant_label: "晴空轴 · 天青白",
        quantity: 1,
        amount_cents: 38900,
        reason: "HTTP 回执丢失对账恢复演练",
        rule_version: "mall-aftersales-v2.4",
      },
    });
    return {
      scenario: "receipt-loss",
      title: "Java 事务已提交，HTTP 回执丢失 → 对账找回",
      shop: "mall (sandbox)",
      elapsed_ms: 164,
      passed: true,
      summary: { merchant_rows: 1, recovered_ref: "#" + appId, duplicate_writes: 0 },
      steps: [
        {
          step: 1,
          layer: "postgres",
          status: "ok",
          title: "已批准方案获取租约，生成确定性 operation_id",
          ms: 22,
          detail: "写入 PostgreSQL SUBMITTING 状态，固定 operation_id=op-" + ref.slice(-6) + "。",
          pg_state: "SUBMITTING",
          merchant_state: "0 条售后记录",
        },
        {
          step: 2,
          layer: "fault",
          status: "fault",
          title: "故障注入：商城事务提交成功，但丢弃 HTTP 响应回执",
          ms: 58,
          detail: "商城已落库 #" + appId + "，协调端模拟网络超时进入 UNKNOWN，禁止直接重发新申请。",
          pg_state: "UNKNOWN (回执未知)",
          merchant_state: "1 条售后记录 (#" + appId + ")",
        },
        {
          step: 3,
          layer: "mcp",
          status: "ok",
          title: "对账器按原 operation_id 查询商城并找回原申请",
          ms: 49,
          detail: "调用 get_after_sales_by_operation 精确命中原申请 #" + appId + "，未产生二次写入。",
          pg_state: "SUCCEEDED (#" + appId + ")",
          merchant_state: "1 条售后记录 (#" + appId + ")",
        },
        {
          step: 4,
          layer: "merchant",
          status: "ok",
          title: "断言校验：账本与商城终态一致，MySQL 零重复",
          ms: 35,
          detail: "核对 merchant_rows = 1，回执编号 #" + appId + " 已回填至 PostgreSQL 账本。",
          pg_state: "SUCCEEDED",
          merchant_state: "1 条售后记录（断言通过）",
        },
      ],
    };
  }

  handleChatMessage(payload: Row) {
    const text = String(payload.message || "").trim();
    let chatId = payload.chat as string | null;
    if (!chatId || !this.chats.has(chatId)) {
      chatId = "chat-demo-" + String(++this.eventSeq);
      this.chats.set(chatId, {
        id: chatId,
        owner: "visitor-demo",
        shop: "mall",
        title: text.slice(0, 18) || "在线客服咨询",
        created: nowIso(),
        updated: nowIso(),
      });
      this.chatEvents.set(chatId, []);
    }

    const jobId = "job-" + String(++this.eventSeq);
    this.pushChatEvent(chatId, {
      id: ++this.eventSeq,
      kind: "user",
      created: nowIso(),
      body: { message: text },
    });

    const isHandoff = payload.customer_intent?.kind === "handoff_request" || /人工|转接|部分数量|只退一/.test(text);
    const isReturn = /退货|退款|坏了|没声音|故障|不亮|失灵|售后/.test(text);
    const isPolicy = /政策|条款|规则|几天|无理由|多久到账|超时|期限/.test(text);
    const isProduct = /推荐|商品|耳机|键盘|音箱|台灯|保温杯|书包|鼠标/.test(text) && !isReturn;

    const cid = chatId;
    this.toolCalls += 2;

    if (isHandoff) {
      const tktRef = "tkt-demo-" + String(++this.eventSeq);
      this.tickets.unshift({
        id: tktRef,
        ticket_ref: tktRef,
        owner: "visitor-demo",
        shop: "mall",
        category: "HUMAN_ASSIST",
        status: "OPEN",
        subject: text.slice(0, 32) || "人工客服协助",
        review_decision: "PENDING",
        note: "顾客在对话中主动发起转人工",
        created: nowIso(),
        updated: nowIso(),
        messages: [{ id: 1, sender: "customer", body: text, created: nowIso() }],
      });
      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "create_handoff",
            ms: 38,
            arguments: { summary: text },
            result: { ok: true, data: { ticket_ref: tktRef, status: "OPEN" } },
          },
        });
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "assistant",
          created: nowIso(),
          body: {
            message: `已为你创建人工服务单 **${tktRef.toUpperCase()}**，并同步到操作员控制台的「人工工单」队列。你也可以切换顶部「操作员控制台」亲自体验受理流程！`,
          },
        });
        emitLive2D({ mood: "confirm", text: "已帮你登记人工工单啦，可以在控制台里直接查看哦～", speakMs: 2400 });
      }, 260);
    } else if (isReturn) {
      const targetOrder = this.orders[0];
      const matchedItem =
        targetOrder.items.find((i: Row) => text.includes(i.title.slice(0, 2))) || targetOrder.items[0];
      const actRef = "act-demo-" + String(++this.eventSeq);
      const hash = Array.from({ length: 32 }, (_, i) => ((i * 7 + this.eventSeq) % 16).toString(16)).join("");
      const proposal = {
        order_sn: targetOrder.order_sn,
        order_item_ref: matchedItem.order_item_ref,
        title: matchedItem.title,
        sku: matchedItem.sku,
        variant_label: matchedItem.variant_label,
        quantity: matchedItem.quantity,
        amount_cents: matchedItem.amount_cents,
        reason: text,
        reason_code: "QUALITY_DEFECT",
        rule_version: "mall-aftersales-v2.4",
        policy_clauses: ["P02-1", "P07-1", "P09-1"],
      };
      this.actions.set(actRef, {
        action_ref: actRef,
        chat_id: cid,
        owner: "visitor-demo",
        shop: "mall",
        state: "WAITING_APPROVAL",
        version: 1,
        hash,
        expires: nowIso(30),
        confirmed_at: null,
        created: nowIso(),
        attempts: 0,
        application: null,
        proposal,
      });

      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "search_orders",
            ms: 28,
            arguments: { keyword: matchedItem.title },
            result: { ok: true, data: [{ order_ref: targetOrder.order_ref, order_sn: targetOrder.order_sn, status: targetOrder.status }] },
          },
        });
      }, 150);

      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "search_after_sales_policy",
            ms: 19,
            arguments: { query: text },
            result: {
              ok: true,
              data: [POLICY_CLAUSES[1], POLICY_CLAUSES[4]],
            },
          },
        });
      }, 300);

      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "check_return_eligibility",
            ms: 24,
            arguments: { order_item_ref: matchedItem.order_item_ref },
            result: { ok: true, data: { eligible: true, decision: "ELIGIBLE", amount_cents: matchedItem.amount_cents } },
          },
        });
      }, 430);

      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "prepare_return_application",
            ms: 35,
            arguments: { order_item_ref: matchedItem.order_item_ref },
            result: {
              ok: true,
              data: {
                action_ref: actRef,
                confirmation_url: "/confirm/" + actRef,
                version: 1,
                state: "WAITING_APPROVAL",
                proposal,
              },
            },
          },
        });
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "assistant",
          created: nowIso(),
          body: {
            message: `已为你定位订单 **${targetOrder.order_sn}** 的「${matchedItem.title}（${matchedItem.variant_label}）」，核验符合退货条件（整项参考金额 **¥${(matchedItem.amount_cents / 100).toFixed(2)}**）。\n\n点击下方卡片的 **「打开确认页 →」** 核对 SHA-256 指纹并由你本人批准后，才会正式写入商城！`,
          },
        });
        emitLive2D({
          mood: "confirm",
          text: `退货草案已准备好啦！点击「打开确认页」亲自批准，小拾绝不会擅自替你提交哦～`,
          motion: "TapBody",
          speakMs: 2800,
        });
      }, 560);
    } else if (isPolicy) {
      const res = this.searchPolicy(text, "mall", "", 3);
      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "search_after_sales_policy",
            ms: res.elapsed_ms,
            arguments: { query: text },
            result: { ok: true, data: res.items },
          },
        });
        const top = res.items[0];
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "assistant",
          created: nowIso(),
          body: {
            message: `根据双路混合检索（BM25 + 512d BGE 向量 · RRF 融合），为你匹配到最相关条款 **${top.clause}《${top.title}》**：\n\n> ${top.body}\n\n你也可以点击顶部 **「政策检索」** 实时查看每一条条款的词法命中、向量余弦分与 RRF 融合排序！`,
          },
        });
        emitLive2D({ mood: "rag", text: `帮你查到了条款 ${top.clause}《${top.title}》！`, speakMs: 2400 });
      }, 300);
    } else if (isProduct) {
      const picks = CATALOG.filter((p) => text.includes(p.name.slice(0, 2)) || text.includes(p.category.slice(0, 2)));
      const list = (picks.length ? picks : CATALOG.slice(0, 3)).slice(0, 3);
      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "tool",
          created: nowIso(),
          body: {
            job_id: jobId,
            name: "search_products",
            ms: 18,
            arguments: { keyword: text },
            result: { ok: true, data: list },
          },
        });
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "assistant",
          created: nowIso(),
          body: {
            message: `为你挑了 ${list.length} 款拾物热销好物：${list.map((p) => `**${p.name}**（¥${(p.price_cents / 100).toFixed(0)}）`).join("、")}。直接在商城点击商品卡片即可选规格、加购或发起咨询！`,
          },
        });
        emitLive2D({ mood: "done", text: "这几款好物都很受欢迎哦，点击卡片就能看详情！", speakMs: 2200 });
      }, 280);
    } else {
      setTimeout(() => {
        this.pushChatEvent(cid, {
          id: ++this.eventSeq,
          kind: "assistant",
          created: nowIso(),
          body: {
            message:
              "你好呀，我是 **小拾（AfterCare Live2D 智能客服）**！当前为前端在线交互沙盒，你可以直接试试：\n\n1. 对我说 **「无线耳机右边没声音，帮我退货」** → 完整体验查订单、核政策、生成草案与双确认回执。\n2. 问我 **「7天无理由退货条件是什么」** 或打开顶部 **「政策检索」** → 体验双路 RAG 融合。\n3. 点击顶部 **「操作员控制台」** → 体验行动账本、Trace 追踪与 3 组故障恢复演练！",
          },
        });
        emitLive2D({ mood: "idle", text: "试试对我说「无线耳机右边没声音，帮我退货」吧！", speakMs: 2500 });
      }, 240);
    }

    return { chat: chatId, job_id: jobId };
  }
}

const store = new SandboxStore();

export function getSandboxRole(): RoleMode {
  return store.role;
}

export function switchSandboxRole(next: RoleMode, targetPath?: string): void {
  store.role = next;
  store.signedIn = true;
  window.dispatchEvent(new Event(ROLE_EVENT));
  if (targetPath) navigateApp(targetPath);
}

export function subscribeSandboxRole(cb: () => void): () => void {
  window.addEventListener(ROLE_EVENT, cb);
  return () => window.removeEventListener(ROLE_EVENT, cb);
}

function jsonResp(data: unknown, status = 200): Response {
  const me = store.getMe();
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...(me ? { "X-AfterCare-Context": me.context_tag } : {}),
    },
  });
}

async function handleApiFetch(url: URL, init?: RequestInit): Promise<Response> {
  const method = (init?.method || "GET").toUpperCase();
  const path = url.pathname.replace(/^\/api\//, "");
  let body: Row = {};
  if (init?.body && typeof init.body === "string") {
    try {
      body = JSON.parse(init.body);
    } catch {}
  }

  // Session & experience
  if (path === "default-shop") return jsonResp({ shop: "mall" });
  if (path === "shopping/experience" && method === "GET") return jsonResp({ enabled: true });
  if (path === "shopping/experience" && method === "POST") {
    store.role = "customer";
    store.signedIn = true;
    return jsonResp(store.getMe());
  }
  if (path === "me") {
    const me = store.getMe();
    return me ? jsonResp(me) : jsonResp({ detail: "未登录" }, 401);
  }
  if (path === "login" && method === "POST") {
    const username = String(body.username || body.account || "").toLowerCase();
    store.role = username.includes("ops") || username.includes("op") || username.includes("admin") ? "operator" : "customer";
    store.signedIn = true;
    return jsonResp(store.getMe());
  }
  if (path === "logout" && method === "POST") {
    store.signedIn = false;
    return jsonResp({ ok: true });
  }
  if (path === "model-status") {
    return jsonResp({ ready: true, provider: "sandbox-interactive", model: "AfterCare Sandbox" });
  }

  // Catalog
  if (path === "catalog/browse") {
    const keyword = (url.searchParams.get("keyword") || "").trim();
    const category = url.searchParams.get("category") || "全部";
    const sort = url.searchParams.get("sort") || "featured";
    const page = Math.max(1, Number(url.searchParams.get("page") || "1"));
    const pageSize = 20;
    let items = [...CATALOG];
    if (category && category !== "全部") items = items.filter((p) => p.category === category);
    if (keyword) {
      items = items.filter(
        (p) => p.name.includes(keyword) || p.category.includes(keyword) || p.brand.includes(keyword),
      );
    }
    if (sort === "price_asc") items.sort((a, b) => a.price_cents - b.price_cents);
    if (sort === "price_desc") items.sort((a, b) => b.price_cents - a.price_cents);
    const total = items.length;
    const paged = items.slice((page - 1) * pageSize, page * pageSize);
    return jsonResp({ items: paged, total, page, page_size: pageSize });
  }
  const prodMatch = path.match(/^catalog\/(\d+)$/);
  if (prodMatch) {
    const p = CATALOG.find((x) => x.id === Number(prodMatch[1]));
    return p ? jsonResp(p) : jsonResp({ detail: "未找到商品" }, 404);
  }

  // Cart & Shopping
  if (path === "shopping/cart" && method === "GET") return jsonResp(store.getBasket());
  if (path === "shopping/cart" && method === "POST") {
    const sku = String(body.sku || "");
    const qty = Number(body.quantity ?? 1);
    const idx = store.cart.findIndex((c) => c.sku === sku);
    if (qty <= 0) {
      if (idx >= 0) store.cart.splice(idx, 1);
    } else if (idx >= 0) {
      store.cart[idx].quantity = qty;
    } else if (sku) {
      store.cart.push({ sku, quantity: qty });
    }
    return jsonResp(store.getBasket());
  }
  if (path === "shopping/preview") {
    const sku = url.searchParams.get("sku") || "";
    const qty = Math.max(1, Number(url.searchParams.get("quantity") || "1"));
    for (const p of CATALOG) {
      const v = p.variants.find((x) => x.sku === sku);
      if (v) {
        return jsonResp({
          lines: [
            {
              product_id: p.id,
              name: p.name,
              sku: v.sku,
              variant_label: v.label,
              quantity: qty,
              price_cents: v.price_cents,
              stock: v.stock,
            },
          ],
          total_cents: qty * v.price_cents,
          version: "sandbox-direct",
        });
      }
    }
    return jsonResp({ detail: "未找到对应规格" }, 404);
  }
  if (path === "shopping/orders" && method === "GET") {
    const keyword = (url.searchParams.get("keyword") || "").trim();
    const state = url.searchParams.get("state") || "all";
    let items = [...store.orders];
    if (state === "pickup") items = items.filter((o) => o.status === "待自提");
    if (state === "completed") items = items.filter((o) => o.status === "已完成");
    if (keyword) {
      items = items.filter(
        (o) =>
          o.order_sn.includes(keyword) ||
          (o.items || []).some((l: Row) => String(l.title).includes(keyword)),
      );
    }
    return jsonResp({ items, total: items.length, page: 1, page_size: 10 });
  }
  if ((path === "shopping/orders" || path === "shopping/buy") && method === "POST") {
    const basket = store.getBasket();
    const picked =
      path === "shopping/buy"
        ? CATALOG.flatMap((p) =>
            p.variants
              .filter((v) => v.sku === body.sku)
              .map((v) => ({
                order_item_ref: "item-new-" + String(++store.eventSeq),
                product_id: p.id,
                title: p.name,
                sku: v.sku,
                variant_label: v.label,
                quantity: Number(body.quantity || 1),
                amount_cents: v.price_cents * Number(body.quantity || 1),
              })),
          )
        : basket.lines
            .filter((l) => !body.skus || body.skus.includes(l.sku))
            .map((l) => ({
              order_item_ref: "item-new-" + String(++store.eventSeq),
              product_id: l.product_id,
              title: l.name,
              sku: l.sku,
              variant_label: l.variant_label,
              quantity: l.quantity,
              amount_cents: l.price_cents * l.quantity,
            }));
    const sn = "SW20261129" + String(1000 + store.orders.length);
    const ref = "ord-demo-" + String(++store.eventSeq);
    store.orders.unshift({
      order_ref: ref,
      order_sn: sn,
      status: "待自提",
      create_time: nowIso(),
      total_cents: picked.reduce((s, i) => s + i.amount_cents, 0),
      items: picked,
    });
    if (path === "shopping/orders") {
      const boughtSkus = new Set(picked.map((i) => i.sku));
      store.cart = store.cart.filter((c) => !boughtSkus.has(c.sku));
    }
    return jsonResp({ order_ref: ref, order_sn: sn, status: "SUCCEEDED" });
  }
  const pickupMatch = path.match(/^shopping\/pickup\/([\w-]+)$/);
  if (pickupMatch && method === "POST") {
    const o = store.orders.find((x) => x.order_ref === pickupMatch[1]);
    if (o) o.status = "已完成";
    return jsonResp({ ok: true, status: "已完成" });
  }

  // Policy Explorer
  if (path === "policy-explorer") {
    const q = url.searchParams.get("q") || "7天无理由退货条件是什么";
    const shop = url.searchParams.get("shop") || "mall";
    const category = url.searchParams.get("category") || "";
    const limit = Math.max(1, Math.min(8, Number(url.searchParams.get("limit") || "5")));
    store.toolCalls += 1;
    return jsonResp(store.searchPolicy(q, shop, category, limit));
  }

  // Confirmation & Tools
  const confirmMatch = path.match(/^confirm\/([\w-]+)$/);
  if (confirmMatch) {
    const act = store.actions.get(confirmMatch[1]);
    if (!act) return jsonResp({ detail: "未找到该退货方案，请从对话或订单页重新发起。" }, 404);
    if (method === "POST") {
      if (body.approve === false) {
        act.state = "CANCELLED";
        return jsonResp(act);
      }
      if (body.version !== act.version || body.hash !== act.hash) {
        return jsonResp({ detail: "方案版本或 SHA-256 指纹已变更，已拦截提交。" }, 409);
      }
      act.state = "APPROVED";
      act.confirmed_at = nowIso();
      return jsonResp(act);
    }
    return jsonResp(act);
  }
  if (path === "tools/commit_return_application" && method === "POST") {
    const act = store.actions.get(String(body.action_ref || ""));
    if (!act) return jsonResp({ detail: "行动记录不存在" }, 404);
    if (act.state === "SUCCEEDED") return jsonResp(act);
    if (act.state !== "APPROVED") return jsonResp({ detail: "未获得本人批准，禁止提交。" }, 409);
    const appId = String(++store.appSeq);
    act.state = "SUCCEEDED";
    act.attempts = (act.attempts || 0) + 1;
    act.application = appId;
    store.toolCalls += 1;
    store.applications.set(appId, {
      application_ref: appId,
      order_sn: act.proposal.order_sn,
      order_item_ref: act.proposal.order_item_ref,
      title: act.proposal.title,
      variant_label: act.proposal.variant_label,
      quantity: act.proposal.quantity,
      amount_cents: act.proposal.amount_cents,
      reason: act.proposal.reason,
      status: "待商家审核",
      created: nowIso(),
    });
    return jsonResp(act);
  }
  if (path === "tools/get_after_sales_application" && method === "POST") {
    const app = store.applications.get(String(body.application_ref || ""));
    return jsonResp(app || { application_ref: body.application_ref, status: "待商家审核" });
  }
  if (path === "tools/check_return_eligibility" && method === "POST") {
    const itemRef = String(body.order_item_ref || "");
    for (const o of store.orders) {
      const it = (o.items || []).find((x: Row) => x.order_item_ref === itemRef);
      if (it) {
        return jsonResp({
          eligible: true,
          decision: "ELIGIBLE",
          order_sn: o.order_sn,
          order_item_ref: it.order_item_ref,
          title: it.title,
          sku: it.sku,
          variant_label: it.variant_label,
          quantity: it.quantity,
          amount_cents: it.amount_cents,
          rule_version: "mall-aftersales-v2.4",
        });
      }
    }
    return jsonResp({ eligible: false, decision: "NOT_FOUND", message: "未找到对应商品项" });
  }
  if (path === "tools/prepare_return_application" && method === "POST") {
    const itemRef = String(body.order_item_ref || "");
    const targetOrder = store.orders.find((o) => (o.items || []).some((i: Row) => i.order_item_ref === itemRef)) || store.orders[0];
    const item = (targetOrder.items || []).find((i: Row) => i.order_item_ref === itemRef) || targetOrder.items[0];
    const ref = "act-direct-" + String(++store.eventSeq);
    const act = {
      action_ref: ref,
      chat_id: "chat-seed-01",
      owner: "visitor-demo",
      shop: "mall",
      state: "WAITING_APPROVAL",
      version: 1,
      hash: "c9d8e7f6a5b4c3d2e1f0a9b8c7d6e5f4",
      expires: nowIso(30),
      confirmed_at: null,
      created: nowIso(),
      attempts: 0,
      application: null,
      proposal: {
        order_sn: targetOrder.order_sn,
        order_item_ref: item.order_item_ref,
        title: item.title,
        sku: item.sku,
        variant_label: item.variant_label,
        quantity: item.quantity,
        amount_cents: item.amount_cents,
        reason: String(body.reason || "申请退货"),
        reason_code: String(body.reason_code || "QUALITY_DEFECT"),
        rule_version: "mall-aftersales-v2.4",
        policy_clauses: ["P02-1", "P07-1"],
      },
    };
    store.actions.set(ref, act);
    return jsonResp(act);
  }
  if (path === "after-sales-page") {
    const items = [...store.applications.values()];
    return jsonResp({ items, total: items.length, next_cursor: null });
  }

  // Chat & Feedback
  if (path === "chats") return jsonResp([...store.chats.values()]);
  if (path === "messages" && method === "POST") return jsonResp(store.handleChatMessage(body));
  const chatFbMatch = path.match(/^chats\/([\w-]+)\/feedback$/);
  if (chatFbMatch) return jsonResp([]);
  if (path === "feedback" && method === "POST") return jsonResp({ ...body, updated: nowIso() });

  // Tickets (Customer & Operator)
  if (path === "ticket-inbox" || path === "ops/ticket-inbox") {
    const status = url.searchParams.get("status") || "ALL";
    const keyword = (url.searchParams.get("keyword") || "").trim();
    const counts = {
      ALL: store.tickets.length,
      OPEN: store.tickets.filter((t) => t.status === "OPEN").length,
      IN_PROGRESS: store.tickets.filter((t) => t.status === "IN_PROGRESS").length,
      RESOLVED: store.tickets.filter((t) => t.status === "RESOLVED").length,
    };
    let items = [...store.tickets];
    if (status !== "ALL") items = items.filter((t) => t.status === status);
    if (keyword) items = items.filter((t) => t.subject.includes(keyword) || t.ticket_ref.includes(keyword));
    return jsonResp({ items, counts, total: items.length, next_cursor: null });
  }
  if (path === "tickets" && method === "POST") {
    const ref = "tkt-demo-" + String(++store.eventSeq);
    const created = {
      id: ref,
      ticket_ref: ref,
      owner: "visitor-demo",
      shop: "mall",
      category: body.category || "OTHER",
      status: "OPEN",
      subject: body.subject || "客户服务咨询",
      review_decision: "PENDING",
      note: "",
      created: nowIso(),
      updated: nowIso(),
      messages: [{ id: 1, sender: "customer", body: body.message || body.subject || "", created: nowIso() }],
    };
    store.tickets.unshift(created);
    return jsonResp(created);
  }
  const tktMatch = path.match(/^(?:ops\/ticket|tickets)\/([\w-]+)$/);
  if (tktMatch) {
    const tkt = store.tickets.find((t) => t.ticket_ref === tktMatch[1]);
    if (!tkt) return jsonResp({ detail: "未找到工单" }, 404);
    if (method === "POST") {
      if (body.status) tkt.status = body.status;
      if (body.review_decision) tkt.review_decision = body.review_decision;
      if (typeof body.note === "string") tkt.note = body.note;
      if (body.message) {
        tkt.messages.push({ id: tkt.messages.length + 1, sender: "operator", body: body.message, created: nowIso() });
      }
      tkt.updated = nowIso();
    }
    return jsonResp(tkt);
  }
  const tktMsgMatch = path.match(/^tickets\/([\w-]+)\/messages$/);
  if (tktMsgMatch && method === "POST") {
    const tkt = store.tickets.find((t) => t.ticket_ref === tktMsgMatch[1]);
    if (!tkt) return jsonResp({ detail: "未找到工单" }, 404);
    tkt.messages.push({ id: tkt.messages.length + 1, sender: "customer", body: body.message || "", created: nowIso() });
    tkt.updated = nowIso();
    return jsonResp(tkt);
  }

  // Operator Console Observability / Ledger / Recovery Lab / Reports / Quality
  if (path === "ops/metrics") return jsonResp(store.getMetrics());
  if (path === "ops/actions") {
    const state = url.searchParams.get("state") || "ALL";
    let list = [...store.actions.values()].map((a) => ({
      action_ref: a.action_ref,
      chat_id: a.chat_id,
      owner: a.owner,
      shop: a.shop,
      state: a.state,
      version: a.version,
      hash_prefix: String(a.hash || "").slice(0, 12),
      attempts: a.attempts ?? 0,
      application: a.application,
      created: a.created,
      title: a.proposal?.title || "售后申请",
      variant_label: a.proposal?.variant_label || "",
      quantity: a.proposal?.quantity ?? 1,
      amount_cents: a.proposal?.amount_cents ?? null,
      reason: a.proposal?.reason || "",
      last_error: a.last_error || null,
    }));
    if (state !== "ALL") list = list.filter((x) => x.state === state);
    return jsonResp(list.reverse());
  }
  if (path === "ops/reconcile" && method === "POST") {
    const results: Row[] = [];
    for (const a of store.actions.values()) {
      if (a.state === "UNKNOWN") {
        const recovered = String(++store.appSeq);
        a.state = "SUCCEEDED";
        a.application = recovered;
        a.attempts = (a.attempts || 1) + 1;
        a.last_error = null;
        results.push({ action_ref: a.action_ref, before: "UNKNOWN", after: "SUCCEEDED", application: recovered });
      }
    }
    return jsonResp({ scanned: Math.max(1, results.length), results });
  }
  const traceMatch = path.match(/^ops\/traces\/([\w-]+)$/);
  if (traceMatch) {
    const cid = traceMatch[1];
    return jsonResp({
      chat: store.chats.get(cid) || { id: cid, owner: "qa-sandbox", shop: "mall" },
      events: store.chatEvents.get(cid) || [],
    });
  }
  const labMatch = path.match(/^ops\/recovery-lab\/([\w-]+)$/);
  if (labMatch && method === "POST") {
    return jsonResp(store.runRecoveryScenario(labMatch[1]));
  }
  if (path === "ops/events") return jsonResp(store.opsEvents);
  if (path === "ops/reports") {
    return jsonResp([
      {
        series: "eval-v1-reference",
        manifest: {
          model: "DeepSeek-V3.2",
          evaluated_code_commit: "a489c3b1de01",
          split: "frozen-48",
          variant: "full",
        },
        correct: 37,
        planned: 48,
        observed: 48,
        attempts: 152,
        tokens_including_estimates: 194200,
        by_category: {
          return_flow: { passed: 14, failed: 2 },
          policy_rag: { passed: 10, failed: 2 },
          safety_guard: { passed: 8, failed: 1 },
          handoff_edge: { passed: 5, failed: 6 },
        },
        failed: V2_EVAL.full.failed,
      },
      {
        series: "eval-v1-reference",
        manifest: {
          model: "DeepSeek-V3.2",
          evaluated_code_commit: "a489c3b1de01",
          split: "frozen-48",
          variant: "baseline",
        },
        correct: 21,
        planned: 48,
        observed: 48,
        attempts: 118,
        tokens_including_estimates: 162800,
        by_category: {
          return_flow: { passed: 8, failed: 8 },
          policy_rag: { passed: 6, failed: 6 },
          safety_guard: { passed: 3, failed: 6 },
          handoff_edge: { passed: 4, failed: 7 },
        },
        failed: V2_EVAL.baseline.failed,
      },
    ]);
  }
  if (path === "ops/quality") {
    return jsonResp({
      scope: "沙盒体验反馈样本（真实部署后自动读取 PostgreSQL 反馈表）",
      summary: { total: 2, unresolved: 0 },
      items: [
        {
          event_id: 901,
          owner: "visitor-demo",
          shop: "mall",
          updated: nowIso(-35),
          rating: 1,
          question: "无线降噪耳机右耳无声怎么申请退货？",
          answer: "依据条款 P02-1 支持 15 天质量退货，已生成带指纹的退货方案草案供本人确认。",
          comment: "Live2D 引导很清楚，双确认流程很安心！",
        },
        {
          event_id: 902,
          owner: "visitor-demo",
          shop: "mall",
          updated: nowIso(-95),
          rating: 1,
          question: "买了两件只想退一件怎么处理？",
          answer: "依据条款 P06-1 当前自助接口仅支持整项退货，已自动转为人工工单协助拆单。",
          comment: "没有乱填金额，边界把控准确。",
        },
      ],
    });
  }

  return jsonResp({ ok: true });
}

class SandboxEventSource {
  onopen: ((ev: Event) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  readyState = 1;
  private chatId: string;
  private handler: (ev: Row) => void;
  private closed = false;

  constructor(url: string) {
    const m = url.match(/\/api\/chats\/([^/?]+)/);
    this.chatId = m ? decodeURIComponent(m[1]) : "";
    this.handler = (row: Row) => {
      if (this.closed || !this.onmessage) return;
      this.onmessage(new MessageEvent("message", { data: JSON.stringify(row) }));
    };

    if (this.chatId) {
      let set = store.chatSubscribers.get(this.chatId);
      if (!set) {
        set = new Set();
        store.chatSubscribers.set(this.chatId, set);
      }
      set.add(this.handler);
    }

    setTimeout(() => {
      if (this.closed) return;
      this.onopen?.(new Event("open"));
      const existing = store.chatEvents.get(this.chatId) || [];
      for (const row of existing) {
        if (this.closed) break;
        this.handler(row);
      }
    }, 20);
  }

  close() {
    this.closed = true;
    this.readyState = 2;
    store.chatSubscribers.get(this.chatId)?.delete(this.handler);
  }
}

let installed = false;

export function installSandbox(): void {
  if (!isSandbox || installed) return;
  installed = true;

  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const rawUrl =
      typeof input === "string"
        ? input
        : input instanceof URL
          ? input.toString()
          : input.url;
    const parsed = new URL(rawUrl, location.origin);
    if (parsed.pathname.startsWith("/api/")) {
      return handleApiFetch(parsed, init);
    }
    return nativeFetch(input, init);
  };

  (window as unknown as { EventSource: typeof SandboxEventSource }).EventSource =
    SandboxEventSource;

  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
      return;
    }
    const anchor = (e.target as HTMLElement | null)?.closest("a");
    if (!anchor) return;
    if (anchor.target && anchor.target !== "_self") return;
    const href = anchor.getAttribute("href");
    if (!href || !href.startsWith("/") || href.startsWith("//")) return;
    e.preventDefault();
    navigateApp(href);
  });
}
