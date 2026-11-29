import { useEffect, useState } from "react";
import listening from "../../media/listening.webp";
import { money, type Contact } from "../../lib/types";
import { Art, captions } from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { Icon } from "../../ui/Icon";
import { cx } from "../../ui/cx";
import { emitLive2D, type Live2DMood } from "../live2d/live2dBus";
import LogoLoop from "../../ui/reactbits/LogoLoop";
import RotatingText from "../../ui/reactbits/RotatingText";
import TiltedCard from "../../ui/reactbits/TiltedCard";

const LIVE2D_TRIGGERS: {
  label: string;
  mood: Live2DMood;
  text: string;
}[] = [
  {
    label: "① 查订单 & BGE 检索",
    mood: "rag",
    text: "收到！正在通过 MCP 核对订单 AC81001，同时用本地 512 维 BGE 向量 + Jieba 双路召回商家售后条款…",
  },
  {
    label: "② 等待本人确认",
    mood: "confirm",
    text: "退货方案 v1 已绑定 SHA-256 指纹与 15 分钟有效期！AI 不能替你批准，请核对金额 ¥51.00 后亲自确认哦～",
  },
  {
    label: "③ 故障拦截警报",
    mood: "alert",
    text: "警报！检测到 HTTP 回执丢失或旧指纹篡改尝试——已拦截越权写入，正在按原 operation_id 精确对账！",
  },
  {
    label: "④ 零重复落库成功",
    mood: "done",
    text: "搞定啦！商城已登记申请 #700124，MySQL 事务校验零重复～记得登记不等于退款已到账哦！",
  },
];

export function Hero() {
  const [activeMood, setActiveMood] = useState<Live2DMood>("idle");
  return (
    <section
      className="market-hero relative isolate overflow-hidden rounded-2xl border border-hairline bg-surface shadow-card"
      style={{
        background:
          "radial-gradient(60% 80% at 86% 14%, rgba(30, 125, 255, 0.14) 0%, transparent 62%), linear-gradient(135deg, #ffffff 0%, #f5f9ff 58%, #eaf3ff 100%)",
      }}
    >
      <div className="grid min-h-[29rem] grid-cols-1 items-center gap-8 p-6 md:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] md:p-11 lg:p-14">
        <div className="market-banner">
          <span className="inline-flex items-center gap-2 rounded-full border border-hairline bg-white/90 px-3.5 py-1 text-xs font-semibold text-agent-ink shadow-xs">
            <i className="size-2 rounded-full bg-agent" />
            SHIWU · 拾物 · Live2D 虚拟客服体验店
          </span>
          <h1 className="mt-5 text-[2.6rem] leading-[1.1] font-semibold tracking-tight text-ink md:text-[3.75rem]">
            无线耳机与器物，
            <span className="mt-2 flex flex-wrap items-center gap-2.5 text-headline font-semibold text-ink-muted md:text-title">
              <span>听得见细节，</span>
              <RotatingText
                texts={["买得放心", "选好规格", "退得明白"]}
                rotationInterval={2600}
                staggerDuration={0.03}
                mainClassName="overflow-hidden rounded-lg bg-agent px-3 py-0.5 font-semibold text-white"
              />
            </span>
          </h1>
          <p className="mt-4 max-w-xl text-sm leading-relaxed text-ink-muted md:text-base">
            右下角常驻定制 <b className="text-ink">WebGL 虚拟客服（白银女仆 / Haru / Hiyori）</b>
            ，支持鼠标银瞳跟随、高马尾物理摆动、触碰互动与实时口型同步，并直接联动订单核验、混合政策 RAG 与可信确认状态机。
          </p>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <LinkButton
              href="/products/83000"
              variant="agent"
              className="banner-buy rounded-full px-6"
              aria-label="去选购 无线耳机系列"
            >
              去选购无线耳机 →
            </LinkButton>
            <LinkButton href="/policy" variant="secondary" className="rounded-full px-5">
              体验政策混合 RAG
            </LinkButton>
            <span className="tabular text-sm text-ink-muted">
              <b className="font-semibold text-ink">¥50</b> 起 · 7 天透明售后
            </span>
          </div>

          <div className="mt-6 border-t border-hairline-soft pt-5">
            <p className="text-xs font-medium text-ink-muted">
              点击触发右下角 Live2D 看板娘实时表情与口型联动：
            </p>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {LIVE2D_TRIGGERS.map((item) => (
                <button
                  key={item.mood}
                  type="button"
                  onClick={() => {
                    setActiveMood(item.mood);
                    emitLive2D({
                      mood: item.mood,
                      text: item.text,
                      motion: "TapBody",
                      speakMs: 2800,
                    });
                  }}
                  className={cx(
                    "rounded-full border px-3 py-1 text-xs font-medium transition-all",
                    activeMood === item.mood
                      ? "border-agent bg-agent text-white"
                      : "border-hairline bg-white/90 text-ink-muted hover:border-agent hover:text-agent-ink",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="relative flex justify-center md:justify-end">
          <TiltedCard
            imageSrc={listening}
            altText="拾物无线耳机产品图"
            containerHeight="min(23rem, 74vw)"
            containerWidth="min(23rem, 74vw)"
            imageHeight="min(23rem, 74vw)"
            imageWidth="min(23rem, 74vw)"
            rotateAmplitude={10}
            scaleOnHover={1.03}
            showTooltip={false}
            floating
            glare={0.28}
            radius={22}
          />
          <div className="pointer-events-none absolute -bottom-3 left-2 hidden items-center gap-2.5 rounded-2xl border border-hairline bg-white/95 px-4 py-2.5 shadow-card backdrop-blur-md sm:flex md:left-0">
            <span className="grid size-7 place-items-center rounded-full bg-success-soft text-success">
              <Icon name="check" className="size-4" strokeWidth={2.4} />
            </span>
            <div className="text-xs">
              <b className="block font-semibold text-ink">可信确认闭环已就绪</b>
              <span className="text-ink-muted">27 项 MCP 工具 · 仅本人批准后落库</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export function ValueMarquee() {
  const items = [...captions, "7 天内可申请退货", "确认后才提交", "Live2D 虚拟客服陪伴"];
  return (
    <LogoLoop
      ariaLabel="拾物商城主题"
      logos={items.map((title) => ({ title, node: <span>{title}</span> }))}
      renderItem={(item, key) => (
        <span key={key} className="flex items-center gap-10 text-sm whitespace-nowrap text-ink-muted">
          {item.title}
          <i className="size-1.5 rounded-full bg-agent" />
        </span>
      )}
      speed={36}
      gap={40}
      logoHeight={20}
      pauseOnHover
      fadeOut
      fadeOutColor="#f4f8ff"
    />
  );
}

const SCENARIOS = [
  {
    key: "confirm",
    tab: "可信确认链路",
    mood: "confirm" as Live2DMood,
    prompt: "这副耳机右边没声音，帮我退了吧。",
    footer: "等你批准才会提交",
    badge: "¥51.00",
    steps: [
      { icon: "orders", label: "读取订单明细", note: "无线耳机 · 雾银灰 · 1 件", ms: "42 ms" },
      { icon: "shield", label: "核验退货资格", note: "符合整项退货 · ¥51.00", ms: "58 ms" },
      { icon: "policy", label: "检索售后政策", note: "命中 3 条商家条款（RRF）", ms: "48 ms" },
      { icon: "lock", label: "生成退货方案", note: "方案 v1 · 绑定 SHA-256 与 15 分钟有效期", ms: "96 ms" },
    ],
  },
  {
    key: "recover",
    tab: "回执丢失恢复",
    mood: "alert" as Live2DMood,
    prompt: "刚刚提交时断网了，帮我核对有没有重复申请。",
    footer: "原申请已找回 · 零重复写入",
    badge: "#700124",
    steps: [
      { icon: "alert", label: "捕获回执丢失", note: "Java 事务已提交 · 账本记为 UNKNOWN", ms: "18 ms" },
      { icon: "refresh", label: "按原 operation 回查", note: "GET /operations/{action_ref}", ms: "37 ms" },
      { icon: "orders", label: "核对商品与金额", note: "MySQL 仅 1 条申请 · 数量一致", ms: "44 ms" },
      { icon: "check", label: "恢复权威状态", note: "UNKNOWN → SUCCEEDED · 待商家审核", ms: "29 ms" },
    ],
  },
  {
    key: "rag",
    tab: "混合政策 RAG",
    mood: "rag" as Live2DMood,
    prompt: "数码配件拆封后有质量问题，退货运费和期限怎么算？",
    footer: "双路召回 + RRF 融合完成",
    badge: "demo-v2",
    steps: [
      { icon: "search", label: "Jieba 词法召回", note: "命中关键词：数码 / 质量 / 期限", ms: "9 ms" },
      { icon: "layers", label: "本地 BGE ONNX 语义路", note: "512 维余弦相似度 Top-8", ms: "31 ms" },
      { icon: "activity", label: "RRF (k=60) 融合排序", note: "P01-1 · P02-1 · P13-1 置顶", ms: "4 ms" },
      { icon: "shield", label: "校验品类与版本指纹", note: "SHA-256 绑定至当前生效规则", ms: "6 ms" },
    ],
  },
];

function AgentDemo({ active }: { active: number }) {
  const scenario = SCENARIOS[active];
  const [step, setStep] = useState(scenario.steps.length);
  useEffect(() => {
    setStep(0);
    const timer = window.setInterval(
      () => setStep((n) => (n >= scenario.steps.length ? scenario.steps.length : n + 1)),
      420,
    );
    return () => window.clearInterval(timer);
  }, [active, scenario.steps.length]);
  const done = step >= scenario.steps.length;
  return (
    <div className="rounded-2xl border border-hairline bg-canvas/75 p-4 md:p-5">
      <div className="flex items-center justify-between text-xs text-ink-muted">
        <span className="flex items-center gap-2 font-medium text-ink">
          <span className={cx("size-2 rounded-full bg-agent", !done && "animate-glow")} />
          {done ? "小拾已完成 MCP 核验" : "小拾正在执行 MCP 工具链路…"}
        </span>
        <span className="rounded-full bg-agent-soft px-2.5 py-0.5 text-[11px] font-semibold text-agent-ink">
          {scenario.tab}
        </span>
      </div>
      <div className="mt-3 flex justify-end">
        <p className="rounded-2xl rounded-tr-xs bg-agent px-3.5 py-2 text-sm font-medium text-white shadow-xs">
          {scenario.prompt}
        </p>
      </div>
      <ul className="mt-3 min-h-[13.5rem] space-y-2">
        {scenario.steps.slice(0, Math.min(step + 1, scenario.steps.length)).map((row) => (
          <li
            key={scenario.key + row.label}
            className="flex animate-rise items-center gap-3 rounded-xl border border-hairline-soft bg-surface px-3 py-2"
          >
            <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-agent-soft text-agent-ink">
              <Icon name={row.icon} className="size-3.5" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium text-ink">{row.label}</span>
              <small className="block truncate text-xs text-ink-muted">{row.note}</small>
            </span>
            <time className="tabular font-mono text-xs text-ink-subtle">{row.ms}</time>
          </li>
        ))}
      </ul>
      <div
        className={cx(
          "mt-3 flex items-center justify-between rounded-xl border border-agent/35 bg-agent-soft/75 px-3.5 py-2.5 text-sm transition-opacity duration-300",
          done ? "opacity-100" : "opacity-0",
        )}
      >
        <span className="flex items-center gap-2 font-medium text-agent-ink">
          <Icon name="lock" className="size-4 text-agent" />
          {scenario.footer}
        </span>
        <b className="tabular font-mono font-semibold text-ink">{scenario.badge}</b>
      </div>
    </div>
  );
}

export function AgentShowcase({ contact }: { contact: Contact }) {
  const [active, setActive] = useState(0);
  const points = [
    ["orders", "自己查", "订单、政策、资格，一步步通过 MCP 核对给你看"],
    ["lock", "你来定", "看过方案、点了批准，绑定版本与指纹才会提交"],
    ["refresh", "不怕断", "回执丢了按原操作编号找回，MySQL 事务零重复"],
  ];
  return (
    <section className={cx(cardClass, "p-6 md:p-9")}>
      <div className="grid grid-cols-1 items-center gap-8 md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] md:gap-10">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-agent-soft px-3 py-1 text-xs font-semibold text-agent-ink">
            MOMOTALK 风格透明核验链路
          </span>
          <h2 className="mt-4 text-title md:text-[2.4rem] md:leading-tight">
            售后，跟小拾<br />
            说一句就行
          </h2>
          <p className="mt-3 max-w-md text-sm leading-relaxed text-ink-muted">
            智能客服会查订单、核资格、拟好方案。没有你的本人批准，它动不了你的订单。
          </p>
          <ul className="mt-5 space-y-3">
            {points.map(([icon, title, desc]) => (
              <li key={title} className="flex items-start gap-3">
                <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-agent-soft text-agent-ink">
                  <Icon name={icon} className="size-4" />
                </span>
                <span className="text-sm">
                  <b className="font-semibold text-ink">{title}</b>
                  <span className="ml-2 text-ink-muted">{desc}</span>
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-6 flex flex-wrap gap-2.5">
            <Button variant="agent" onClick={() => contact()}>
              打开在线客服
            </Button>
            <LinkButton href="/policy" variant="secondary">
              体验政策 RAG 检索 →
            </LinkButton>
          </div>
        </div>
        <div className="space-y-3">
          <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Agent 工程能力演示">
            {SCENARIOS.map((sc, idx) => (
              <button
                key={sc.key}
                type="button"
                role="tab"
                aria-selected={active === idx}
                onClick={() => {
                  setActive(idx);
                  emitLive2D({
                    mood: sc.mood,
                    text: `正在为你演示「${sc.tab}」：${sc.prompt}`,
                    motion: "TapBody",
                  });
                }}
                className={cx(
                  "rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors",
                  active === idx
                    ? "bg-agent text-white shadow-xs"
                    : "bg-surface-2 text-ink-muted hover:text-ink",
                )}
              >
                {sc.tab}
              </button>
            ))}
          </div>
          <AgentDemo active={active} />
        </div>
      </div>
    </section>
  );
}

export type Recent = { id: number; name: string; price_cents: number | null };
const RECENT_KEY = "shiwu:recent";

export function rememberProduct(item: Recent) {
  try {
    const list: Recent[] = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
    localStorage.setItem(
      RECENT_KEY,
      JSON.stringify([item, ...list.filter((x) => x.id !== item.id)].slice(0, 8)),
    );
  } catch {}
}

export function RecentlyViewed({ exclude }: { exclude?: number }) {
  const [items, setItems] = useState<Recent[]>([]);
  useEffect(() => {
    try {
      setItems(
        (JSON.parse(localStorage.getItem(RECENT_KEY) || "[]") as Recent[]).filter(
          (x) => x.id !== exclude,
        ),
      );
    } catch {}
  }, [exclude]);
  if (!items.length) return null;
  return (
    <section>
      <h2 className="mb-3 text-card">最近看过</h2>
      <div className="scroll-hidden -mx-4 flex gap-3 overflow-x-auto px-4 md:mx-0 md:px-0">
        {items.map((item) => (
          <a
            key={item.id}
            href={"/products/" + item.id}
            aria-label={"再看看" + item.name}
            className="group flex w-56 shrink-0 items-center gap-3 rounded-xl border border-hairline-soft bg-surface p-2 shadow-card transition-transform hover:-translate-y-0.5"
          >
            <Art name={item.name} className="size-14 rounded-md" />
            <span className="min-w-0">
              <b className="block truncate text-sm font-medium">{item.name}</b>
              <small className="tabular block text-sm text-ink-muted">{money(item.price_cents)}</small>
            </span>
          </a>
        ))}
      </div>
    </section>
  );
}
