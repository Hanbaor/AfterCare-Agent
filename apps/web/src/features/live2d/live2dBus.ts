export type Live2DMood = "idle" | "rag" | "confirm" | "alert" | "done" | "shy";

export type Live2DModelId = "maid" | "haru" | "hiyori";

export type Live2DModelSpec = {
  id: Live2DModelId;
  name: string;
  role: string;
  engine: "webgl-rig" | "cubism";
  path: string;
  scale: number;
  position: [number, number];
  expressions: Partial<Record<Live2DMood, string>>;
};

const BASE = (import.meta.env.BASE_URL || "/").replace(/\/?$/, "/");

export const LIVE2D_MODELS: Record<Live2DModelId, Live2DModelSpec> = {
  maid: {
    id: "maid",
    name: "白银女仆",
    role: "专属售后女仆",
    engine: "webgl-rig",
    path: `${BASE}live2d/SilverMaid/base.png`,
    scale: 1,
    position: [0, 0],
    expressions: {
      idle: "冷静待机",
      rag: "专注核验",
      confirm: "专注核验",
      alert: "叹气警报",
      done: "满意微笑",
      shy: "傲娇脸红",
    },
  },
  haru: {
    id: "haru",
    name: "小拾 · Haru",
    role: "首席售后顾问",
    engine: "cubism",
    path: `${BASE}live2d/Haru/Haru.model3.json`,
    scale: 1.9,
    position: [0, -0.78],
    expressions: {
      idle: "F01",
      rag: "F08",
      confirm: "F02",
      alert: "F06",
      done: "F05",
      shy: "F07",
    },
  },
  hiyori: {
    id: "hiyori",
    name: "小拾 · Hiyori",
    role: "元气商城助理",
    engine: "cubism",
    path: `${BASE}live2d/Hiyori/Hiyori.model3.json`,
    scale: 1.85,
    position: [0, -0.72],
    expressions: {},
  },
};

export const MOOD_META: Record<
  Live2DMood,
  { badge: string; tone: string; defaultText: string }
> = {
  idle: {
    badge: "专属女仆待命",
    tone: "bg-success-soft text-success",
    defaultText:
      "欢迎回到拾物商城。我是专属白银女仆——查订单、核对政策或办理退货，直接吩咐我就好。",
  },
  rag: {
    badge: "政策检索中",
    tone: "bg-agent-soft text-agent-ink",
    defaultText:
      "收到！正在通过 MCP 核对订单，并用本地 512 维 BGE 向量 + Jieba 双路召回商家政策条款…",
  },
  confirm: {
    badge: "等待本人批准",
    tone: "bg-agent-soft text-agent-ink",
    defaultText:
      "方案已经绑定好版本与 SHA-256 指纹啦！我没有权限替你点批准，请核对金额后亲自确认哦～",
  },
  alert: {
    badge: "防线拦截 / 对账",
    tone: "bg-danger-soft text-danger",
    defaultText:
      "警报！检测到回执丢失或旧指纹篡改尝试——已拦截越权写入，正在按原 operation_id 精确对账！",
  },
  done: {
    badge: "零重复落库",
    tone: "bg-success-soft text-success",
    defaultText:
      "搞定啦！申请已成功登记且 MySQL 校验零重复～记得登记回执不等于退款已到账哦！",
  },
  shy: {
    badge: "互动中",
    tone: "bg-agent-soft text-agent-ink",
    defaultText: "哎呀～别老戳我啦，有什么商品或售后问题直接点「找小拾聊天」吧！",
  },
};

export type Live2DPayload = {
  mood?: Live2DMood;
  badge?: string;
  text?: string;
  motion?: string;
  speakMs?: number;
};

const EVENT_NAME = "aftercare:live2d";

export function emitLive2D(payload: Live2DPayload) {
  window.dispatchEvent(new CustomEvent<Live2DPayload>(EVENT_NAME, { detail: payload }));
}

export function onLive2D(handler: (payload: Live2DPayload) => void) {
  const listener = (e: Event) => {
    handler((e as CustomEvent<Live2DPayload>).detail || {});
  };
  window.addEventListener(EVENT_NAME, listener);
  return () => window.removeEventListener(EVENT_NAME, listener);
}
