import { useEffect, useState, type FormEvent } from "react";
import { dateText, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { LoadingState } from "../../ui/States";
import { toast } from "../../ui/Toast";

type MemoryItem = {
  id: string;
  tier: "semantic" | "episodic" | "procedural";
  tier_label: string;
  slot_key: string;
  content: string;
  confidence: number;
  access_count: number;
  valid_from: string;
  valid_to: string | null;
  last_accessed: string;
  active: boolean;
  score?: number;
  similarity?: number;
  recency?: number;
};

type MemoryResponse = {
  scope: "buyer" | "merchant";
  stats: {
    active_count: number;
    semantic_count: number;
    episodic_count: number;
    procedural_count: number;
    superseded_count: number;
    zettelkasten_links?: number;
  };
  items: MemoryItem[];
};

const TIER_BADGE: Record<string, string> = {
  semantic: "bg-[#f4f1eb] text-[#171513] border-[#e2ddd3]",
  procedural: "bg-[#171513] text-white border-[#171513]",
  episodic: "bg-canvas text-ink-muted border-hairline",
};

export function MemoryPanel({
  api,
  scope = "buyer",
  compact = false,
}: {
  api: Api;
  scope?: "buyer" | "merchant";
  compact?: boolean;
}) {
  const [data, setData] = useState<MemoryResponse | null>(null);
  const [includeHistory, setIncludeHistory] = useState(false);
  const [tier, setTier] = useState<"semantic" | "procedural">(
    scope === "merchant" ? "procedural" : "semantic",
  );
  const [content, setContent] = useState("");
  const [forgetCmd, setForgetCmd] = useState("");
  const [forgetting, setForgetting] = useState(false);
  const [recallQuery, setRecallQuery] = useState("");
  const [recalled, setRecalled] = useState<MemoryItem[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [consolidating, setConsolidating] = useState(false);

  async function load(hist = includeHistory) {
    try {
      const res: MemoryResponse = await api(
        "memory" + (hist ? "?include_history=true" : ""),
      );
      setData(res);
    } catch {
      setData(null);
    }
  }

  useEffect(() => {
    void load(includeHistory);
  }, [includeHistory]);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    if (!content.trim() || busy) return;
    setBusy(true);
    try {
      await api("memory", { tier, content: content.trim() });
      setContent("");
      toast("已写入长期记忆");
      await load();
    } catch (err) {
      toast((err as Error).message || "保存失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleForget(id: string) {
    try {
      await api("/api/memory/" + id, { method: "DELETE" });
      toast("已遗忘该条记忆");
      await load();
      if (recalled) {
        setRecalled((prev) => (prev ? prev.filter((x) => x.id !== id) : null));
      }
    } catch (err) {
      toast((err as Error).message || "删除失败");
    }
  }

  async function handleNaturalForget(e: FormEvent) {
    e.preventDefault();
    if (!forgetCmd.trim() || forgetting) return;
    setForgetting(true);
    try {
      const res = await api("memory/forget-natural", { instruction: forgetCmd.trim() });
      if (res?.ok) {
        toast(`自然语言遗忘完成：已失效 ${res.forgotten} 条相关记忆`);
        setForgetCmd("");
        await load();
      } else {
        toast(res?.detail || "未识别到明确的遗忘维度");
      }
    } catch (err) {
      toast((err as Error).message || "遗忘指令执行失败");
    } finally {
      setForgetting(false);
    }
  }

  async function handleConsolidate() {
    setConsolidating(true);
    try {
      const res = await api("memory/consolidate", {});
      toast(
        `记忆整理完成：合并 ${res.merged} 条重复、归档 ${res.archived} 条旧经历，当前活跃 ${res.active_remaining} 条`,
      );
      await load();
    } catch (err) {
      toast((err as Error).message || "整理失败");
    } finally {
      setConsolidating(false);
    }
  }

  async function handleRecall(e: FormEvent) {
    e.preventDefault();
    if (!recallQuery.trim()) {
      setRecalled(null);
      return;
    }
    try {
      const res = await api("memory/recall", { query: recallQuery.trim(), limit: 5 });
      setRecalled(res.items || []);
    } catch (err) {
      toast((err as Error).message || "召回测试失败");
    }
  }

  const isMerchant = scope === "merchant";

  return (
    <section className={cx(cardClass, compact ? "space-y-3 p-4" : "space-y-5 p-5")}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className={compact ? "text-sm font-semibold text-ink" : "text-base font-semibold text-ink"}>
            {isMerchant ? "门店 SOP 与长期记忆" : "AI 乐手画像与长期记忆"}
          </h2>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <span className="rounded bg-[#f4f1eb] px-2 py-0.5 text-[10px] font-medium text-ink">
              防记忆投毒准入护栏已开启
            </span>
            <span className="rounded bg-canvas px-2 py-0.5 text-[10px] text-ink-muted">
              A-MEM 卡片盒联想图谱（{data?.stats.zettelkasten_links ?? 0} 条关联）· 支持自然语言遗忘
            </span>
          </div>
          <p className="mt-0.5 text-xs text-ink-muted">
            {isMerchant
              ? "CoALA 三层记忆 · 经营助手将自动遵循门店程序化 SOP 与历史运营偏好。"
              : "CoALA 三层双时态记忆 · 乐器客服跨会话记住你的偏好与规则，你可随时查看或一键遗忘。"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={consolidating}
            onClick={() => void handleConsolidate()}
          >
            {consolidating ? "整理中…" : "整理合并"}
          </Button>
          {!compact && (
            <button
              type="button"
              onClick={() => setIncludeHistory((v) => !v)}
              className="text-xs font-medium text-ink-muted underline-offset-4 hover:text-ink hover:underline"
            >
              {includeHistory ? "仅看生效记忆" : `查看历史变更 (${data?.stats.superseded_count ?? 0})`}
            </button>
          )}
        </div>
      </div>

      {!compact && data && (
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <div className="rounded-xl border border-[#ece9e2] bg-[#faf9f6] px-3.5 py-2.5">
            <span className="block text-[11px] text-ink-muted">当前生效</span>
            <strong className="tabular text-lg font-bold text-ink">{data.stats.active_count}</strong>
          </div>
          <div className="rounded-xl border border-[#ece9e2] bg-[#faf9f6] px-3.5 py-2.5">
            <span className="block text-[11px] text-ink-muted">语义偏好</span>
            <strong className="tabular text-lg font-bold text-ink">{data.stats.semantic_count}</strong>
          </div>
          <div className="rounded-xl border border-[#ece9e2] bg-[#faf9f6] px-3.5 py-2.5">
            <span className="block text-[11px] text-ink-muted">专属规则 (SOP)</span>
            <strong className="tabular text-lg font-bold text-ink">{data.stats.procedural_count}</strong>
          </div>
          <div className="rounded-xl border border-[#ece9e2] bg-[#faf9f6] px-3.5 py-2.5">
            <span className="block text-[11px] text-ink-muted">情景经历</span>
            <strong className="tabular text-lg font-bold text-ink">{data.stats.episodic_count}</strong>
          </div>
        </div>
      )}

      <form onSubmit={(e) => void handleAdd(e)} className="flex flex-col gap-2 sm:flex-row">
        <select
          aria-label="记忆层级"
          className={cx(selectClass, "h-11! sm:w-36")}
          value={tier}
          onChange={(e) => setTier(e.target.value as "semantic" | "procedural")}
        >
          <option value="semantic">{isMerchant ? "门店特性" : "乐手偏好"}</option>
          <option value="procedural">{isMerchant ? "门店 SOP" : "专属规则"}</option>
        </select>
        <input
          className={cx(inputClass, "flex-1")}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          maxLength={240}
          placeholder={
            isMerchant
              ? "输入门店长期规则，例如：全单吉他发货前必须测量弦距并放 49%RH 恒湿包…"
              : "告诉 AI 记住你的偏好，例如：偏好 Fender 单线圈音色、预算 1 万以内、优先上海自提…"
          }
        />
        <Button type="submit" disabled={busy || !content.trim()}>
          {busy ? "写入中…" : "记住"}
        </Button>
      </form>

      {!compact && (
        <form onSubmit={(e) => void handleNaturalForget(e)} className="flex flex-col gap-2 sm:flex-row">
          <input
            className={cx(inputClass, "flex-1")}
            value={forgetCmd}
            onChange={(e) => setForgetCmd(e.target.value)}
            maxLength={120}
            placeholder="自然语言遗忘，例如：忘记我的预算偏好、不再记住静音场景…"
          />
          <Button type="submit" variant="secondary" disabled={forgetting || !forgetCmd.trim()}>
            {forgetting ? "执行中…" : "自然语言遗忘"}
          </Button>
        </form>
      )}

      {!compact && (
        <form onSubmit={(e) => void handleRecall(e)} className="flex flex-col gap-2 rounded-xl border border-[#ece9e2] bg-[#faf9f6] p-3 sm:flex-row">
          <input
            className={cx(inputClass, "h-9! flex-1 bg-surface")}
            value={recallQuery}
            onChange={(e) => setRecallQuery(e.target.value)}
            placeholder="测试 pgvector 语义记忆召回：输入任意提问（如「深夜练琴推荐」）…"
          />
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" type="submit">
              语义召回测试
            </Button>
            {recalled && (
              <Button size="sm" variant="ghost" type="button" onClick={() => { setRecalled(null); setRecallQuery(""); }}>
                重置
              </Button>
            )}
          </div>
        </form>
      )}

      {recalled && (
        <div className="space-y-2 rounded-xl border border-ink/20 bg-[#faf9f6] p-3.5">
          <div className="text-xs font-semibold text-ink">
            召回结果（Top {recalled.length} · 向量相似度 + 时间衰减 + 置信度综合排序）
          </div>
          {recalled.map((m) => (
            <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface px-3 py-2 text-xs">
              <div className="min-w-0 flex-1">
                <span className={cx("mr-2 inline-block rounded-full border px-2 py-0.5 text-[10px] font-medium", TIER_BADGE[m.tier])}>
                  {m.tier_label}
                </span>
                <span className="text-ink">{m.content}</span>
              </div>
              <span className="tabular shrink-0 text-[11px] text-ink-muted">
                综合 {m.score?.toFixed(2)} · 语义 {m.similarity?.toFixed(2)} · 衰减 {m.recency?.toFixed(2)}
              </span>
            </div>
          ))}
        </div>
      )}

      {!data ? (
        <LoadingState>正在读取长期记忆…</LoadingState>
      ) : data.items.length === 0 ? (
        <p className="py-4 text-center text-xs text-ink-muted">
          暂无已保存的长期记忆。你在与客服对话或上方输入偏好后，系统会自动沉淀。
        </p>
      ) : (
        <ul className="divide-y divide-hairline-soft rounded-xl border border-[#ece9e2] bg-surface">
          {(compact ? data.items.slice(0, 5) : data.items).map((m) => (
            <li
              key={m.id}
              className={cx(
                "flex flex-wrap items-start justify-between gap-3 px-4 py-3 text-sm",
                !m.active && "bg-canvas/60 opacity-65",
              )}
            >
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={cx("rounded-full border px-2 py-0.5 text-[11px] font-medium", TIER_BADGE[m.tier])}>
                    {m.tier_label}
                  </span>
                  {!m.active && (
                    <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[10px] text-ink-muted">
                      已更新替代
                    </span>
                  )}
                  <span className="tabular text-[11px] text-ink-subtle">
                    置信度 {Math.round(m.confidence * 100)}% · 调用 {m.access_count} 次 · {dateText(m.last_accessed)}
                  </span>
                </div>
                <p className={cx("text-sm leading-relaxed text-ink", !m.active && "line-through")}>
                  {m.content}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void handleForget(m.id)}
                className="shrink-0 text-xs text-ink-muted hover:text-danger"
              >
                遗忘
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
