import { useEffect, useState } from "react";
import listening from "../../media/listening.webp";
import { money, type Contact } from "../../lib/types";
import { Art, captions } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { AgentMark, Icon } from "../../ui/Icon";
import { cx } from "../../ui/cx";
import Aurora from "../../ui/reactbits/Aurora";
import BlurText from "../../ui/reactbits/BlurText";
import DecryptedText from "../../ui/reactbits/DecryptedText";
import FadeContent from "../../ui/reactbits/FadeContent";
import LogoLoop from "../../ui/reactbits/LogoLoop";
import RotatingText from "../../ui/reactbits/RotatingText";
import ShinyText from "../../ui/reactbits/ShinyText";
import SpotlightCard from "../../ui/reactbits/SpotlightCard";
import StarBorder from "../../ui/reactbits/StarBorder";
import TiltedCard from "../../ui/reactbits/TiltedCard";

export function Hero() {
  return (
    <section className="market-hero relative isolate overflow-hidden rounded-2xl bg-black text-white">
      <div className="absolute inset-0 -z-10 opacity-80" aria-hidden="true">
        <Aurora
          colorStops={["#ff5600", "#ffb066", "#5a1800"]}
          amplitude={1.15}
          blend={0.6}
          speed={0.55}
        />
      </div>
      <div className="grid min-h-[34rem] grid-cols-1 items-center gap-8 p-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] md:p-12 lg:p-16">
        <div className="market-banner">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/5 px-3 py-1 text-xs backdrop-blur">
            <i className="size-1.5 rounded-full bg-agent" />
            拾物数码 · 音频系列
          </span>
          <h1 className="mt-5 text-[3.5rem] leading-none font-semibold tracking-tight md:text-[5.5rem]">
            <BlurText text="无线耳机" animateBy="letters" delay={90} trigger="load" direction="bottom" />
          </h1>
          <div className="mt-5 flex flex-wrap items-center gap-2 text-lead md:text-card">
            <span className="text-inverse-muted">听得见细节，</span>
            <RotatingText
              texts={["买得放心", "选好规格", "退得明白"]}
              rotationInterval={2600}
              staggerDuration={0.03}
              mainClassName="overflow-hidden rounded-md bg-agent px-2.5 py-0.5 font-semibold text-white"
            />
          </div>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <StarBorder
              as="a"
              href="/products/83000"
              color="#ff5600"
              backgroundColor="#ffffff"
              textColor="#111111"
              className="banner-buy font-medium"
              aria-label="去选购 无线耳机系列"
            >
              去选购 →
            </StarBorder>
            <span className="tabular text-sm text-inverse-muted">
              <b className="text-lead font-semibold text-white">¥50</b> 起 · 到店自提
            </span>
          </div>
        </div>
        <div className="flex justify-center md:justify-end">
          <TiltedCard
            imageSrc={listening}
            altText="拾物无线耳机产品图"
            containerHeight="min(26rem, 72vw)"
            containerWidth="min(26rem, 72vw)"
            imageHeight="min(26rem, 72vw)"
            imageWidth="min(26rem, 72vw)"
            rotateAmplitude={12}
            scaleOnHover={1.04}
            showTooltip={false}
            floating
            glare={0.35}
            radius={24}
          />
        </div>
      </div>
    </section>
  );
}

export function ValueMarquee() {
  const items = [...captions, "7 天内可申请退货", "确认后才提交", "到店自提免运费"];
  return (
    <LogoLoop
      ariaLabel="拾物商城主题"
      logos={items.map((title) => ({ title, node: <span>{title}</span> }))}
      renderItem={(item, key) => (
        <span key={key} className="flex items-center gap-10 text-sm whitespace-nowrap text-ink-muted">
          {item.title}
          <i className="size-1 rounded-full bg-agent" />
        </span>
      )}
      speed={36}
      gap={40}
      logoHeight={20}
      pauseOnHover
      fadeOut
      fadeOutColor="#f5f1ec"
    />
  );
}

const SCENARIOS = [
  {
    key: "confirm",
    tab: "可信确认链路",
    prompt: "这副耳机右边没声音，帮我退了吧。",
    footer: "等你批准才会提交",
    badge: "¥51.00",
    steps: [
      { icon: "orders", label: "读取订单明细", note: "无线耳机 · 雾银灰 · 1 件", ms: "42 ms" },
      { icon: "shield", label: "核验退货资格", note: "符合整项退货 · ¥51.00", ms: "58 ms" },
      { icon: "policy", label: "检索售后政策", note: "命中 3 条商家条款（RRF）", ms: "131 ms" },
      { icon: "lock", label: "生成退货方案", note: "方案 v1 · 绑定哈希与 15 分钟有效期", ms: "96 ms" },
    ],
  },
  {
    key: "recover",
    tab: "回执丢失恢复",
    prompt: "刚刚提交时断网了，帮我核对有没有重复申请。",
    footer: "原申请已找回 · 零重复写入",
    badge: "#700110",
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
    prompt: "数码配件拆封后有质量问题，退货运费和期限怎么算？",
    footer: "双路召回 + RRF 融合完成",
    badge: "demo-v2",
    steps: [
      { icon: "search", label: "Jieba 词法召回", note: "命中关键词：数码 / 质量 / 期限", ms: "9 ms" },
      { icon: "spark", label: "本地 BGE ONNX 语义路", note: "512 维余弦相似度 Top-8", ms: "31 ms" },
      { icon: "layers", label: "RRF (k=60) 融合排序", note: "P01-1 · P02-1 · P13-1 置顶", ms: "4 ms" },
      { icon: "shield", label: "校验品类与版本指纹", note: "SHA-256 绑定至当前生效规则", ms: "6 ms" },
    ],
  },
];

/** Interactive 3-scenario illustration of the Agent's engineering safeguards. */
function AgentDemo({ active }: { active: number }) {
  const scenario = SCENARIOS[active];
  const [step, setStep] = useState(0);
  useEffect(() => {
    setStep(0);
    const timer = window.setInterval(
      () => setStep((n) => (n >= scenario.steps.length + 2 ? 0 : n + 1)),
      1300,
    );
    return () => window.clearInterval(timer);
  }, [active, scenario.steps.length]);
  const done = step >= scenario.steps.length;
  return (
    <div className="rounded-xl border border-white/10 bg-black/45 p-4 md:p-5" aria-hidden="true">
      <div className="flex items-center justify-between text-xs text-inverse-muted">
        <span className="flex items-center gap-2">
          <AgentMark className="size-5 [&_svg]:size-3" active={!done} />
          {done ? (
            "Agent 已完成核验"
          ) : (
            <ShinyText text="Agent 正在执行 MCP 链路" color="#a9a8a3" shineColor="#ffffff" speed={1.6} />
          )}
        </span>
        <span className="rounded-xs bg-white/10 px-2 py-0.5 text-[11px] text-white/80">
          {scenario.tab}
        </span>
      </div>
      <p className="mt-3 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white">
        {scenario.prompt}
      </p>
      <ul className="mt-3 min-h-[13.5rem] space-y-2">
        {scenario.steps.slice(0, Math.min(step + 1, scenario.steps.length)).map((row) => (
          <li key={scenario.key + row.label} className="flex animate-rise items-center gap-3">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-white text-ink">
              <Icon name={row.icon} className="size-3.5" />
            </span>
            <span className="min-w-0 flex-1">
              <DecryptedText
                text={row.label}
                animateOn="view"
                sequential
                speed={40}
                useOriginalCharsOnly
                className="text-sm text-white"
                encryptedClassName="text-sm text-agent"
              />
              <small className="block truncate text-xs text-inverse-muted">{row.note}</small>
            </span>
            <time className="tabular text-xs text-inverse-muted">{row.ms}</time>
          </li>
        ))}
      </ul>
      <div
        className={cx(
          "mt-2 flex items-center justify-between rounded-lg border border-agent bg-agent/10 px-3 py-2 text-sm transition-opacity duration-300",
          done ? "opacity-100" : "opacity-0",
        )}
      >
        <span className="flex items-center gap-2 text-white">
          <Icon name="lock" className="size-4 text-agent" />
          {scenario.footer}
        </span>
        <b className="tabular font-semibold text-white">{scenario.badge}</b>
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
    <FadeContent duration={0.8} threshold={0.15}>
      <SpotlightCard
        theme="dark"
        spotlightColor="rgba(255, 86, 0, 0.28)"
        className="rounded-2xl border border-white/10 bg-inverse p-6 text-white shadow-overlay md:p-10"
      >
        <div className="grid grid-cols-1 items-center gap-8 md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] md:gap-12">
          <div>
            <AgentMark className="size-10 [&_svg]:size-5" />
            <h2 className="mt-4 text-title md:text-[2.75rem] md:leading-tight">
              售后，<br />
              说一句就行
            </h2>
            <p className="mt-3 max-w-md text-inverse-muted">
              智能客服会查订单、核资格、拟好方案。没有你的本人批准，它动不了你的订单。
            </p>
            <ul className="mt-6 space-y-3">
              {points.map(([icon, title, desc]) => (
                <li key={title} className="flex items-start gap-3">
                  <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-md bg-white/10">
                    <Icon name={icon} className="size-4" />
                  </span>
                  <span className="text-sm">
                    <b className="font-semibold">{title}</b>
                    <span className="ml-2 text-inverse-muted">{desc}</span>
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-7 flex flex-wrap gap-2.5">
              <Button variant="secondary" className="border-transparent" onClick={() => contact()}>
                联系客服
              </Button>
              <a
                href="/policy"
                className="inline-flex h-10 items-center gap-1.5 rounded-md border border-white/20 bg-white/5 px-4 text-sm font-medium text-white transition-colors hover:bg-white/15"
              >
                体验政策 RAG 检索 →
              </a>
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
                  onClick={() => setActive(idx)}
                  className={cx(
                    "rounded-full px-3 py-1 text-xs font-medium transition-colors",
                    active === idx
                      ? "bg-agent text-white"
                      : "bg-white/10 text-inverse-muted hover:bg-white/15 hover:text-white",
                  )}
                >
                  {sc.tab}
                </button>
              ))}
            </div>
            <AgentDemo active={active} />
          </div>
        </div>
      </SpotlightCard>
    </FadeContent>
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
            className="group flex w-56 shrink-0 items-center gap-3 rounded-lg bg-surface p-2 transition-transform hover:-translate-y-0.5"
          >
            <Art name={item.name} className="size-14 rounded-sm" />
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
