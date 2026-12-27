import { useEffect, useState, type FormEvent } from "react";
import Markdown from "react-markdown";
import type { Api } from "../../lib/types";
import { MemoryPanel } from "../store/MemoryPanel";
import { Button } from "../../ui/Button";
import { inputClass } from "../../ui/Field";

type Turn = {
  role: "user" | "assistant";
  content: string;
  policies?: { clause: string; title: string }[];
  model?: string;
};

const QUICK_PROMPTS: { label: string; prompt: string }[] = [
  { label: "今日待办", prompt: "帮我汇总今天店铺的经营待办（待备货、待审退货、低库存和买家工单）" },
  { label: "低库存补货", prompt: "哪些乐器 SKU 库存紧张需要尽快补货？请按优先级列出" },
  { label: "待审退货要点", prompt: "结合 CC Shop 器乐售后政策，总结本店目前待审退货的处理要点" },
  { label: "发货提醒话术", prompt: "帮我起草一段发给吉他买家的出货调校与防震收货提示" },
];

export function MerchantCopilot({
  api,
  storeName,
  initialPrompt,
  onConsumePrompt,
}: {
  api: Api;
  storeName: string;
  initialPrompt?: string;
  onConsumePrompt?: () => void;
}) {
  const storageKey = "cc-merchant-copilot-turns:" + storeName;
  const [turns, setTurns] = useState<Turn[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storageKey) || "[]");
    } catch {
      return [];
    }
  });
  useEffect(() => {
    try {
      setTurns(JSON.parse(sessionStorage.getItem(storageKey) || "[]"));
    } catch {
      setTurns([]);
    }
  }, [storageKey]);
  useEffect(() => {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(turns.slice(-20)));
    } catch {}
  }, [storageKey, turns]);
  const [draft, setDraft] = useState("");
  useEffect(() => {
    if (initialPrompt && initialPrompt.trim()) {
      setDraft(initialPrompt.trim());
      onConsumePrompt?.();
    }
  }, [initialPrompt]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function ask(text: string) {
    const clean = text.trim();
    if (!clean || busy) return;
    const nextTurns: Turn[] = [...turns, { role: "user", content: clean }];
    setTurns(nextTurns);
    setDraft("");
    setBusy(true);
    setError("");
    try {
      const res = await api("merchant/copilot/chat", {
        messages: nextTurns.map((t) => ({ role: t.role, content: t.content })),
      });
      setTurns([
        ...nextTurns,
        {
          role: "assistant",
          content: res.reply,
          policies: res.policies,
          model: res.model,
        },
      ]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void ask(draft);
  }

  return (
    <section className="merchant-panel space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1>{storeName} · 经营助手</h1>
          <p className="mt-1 text-sm text-ink-muted">
            基于本店实时库存、订单、退货与工单提供建议。
          </p>
        </div>
        {turns.length > 0 && (
          <Button size="sm" variant="ghost" onClick={() => setTurns([])} disabled={busy}>
            清空对话
          </Button>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q.label}
            type="button"
            disabled={busy}
            onClick={() => void ask(q.prompt)}
            className="rounded-full border border-hairline bg-canvas px-3 py-1.5 text-xs text-ink-2 transition-colors hover:border-ink hover:bg-surface disabled:opacity-50"
          >
            {q.label}
          </button>
        ))}
      </div>

      <div className="min-h-64 max-h-[520px] space-y-3 overflow-y-auto rounded-lg border border-hairline-soft bg-canvas p-4">
        {!turns.length && (
          <div className="py-10 text-center text-sm text-ink-muted">
            选择上方快捷问题，或直接输入经营问题。
          </div>
        )}
        {turns.map((t, idx) => (
          <div
            key={idx}
            className={
              t.role === "user"
                ? "ml-auto w-fit max-w-[78%] rounded-2xl bg-[#181614] px-4 py-2.5 text-sm text-white"
                : "mr-auto max-w-[92%] rounded-xl border border-hairline bg-surface p-4 text-sm text-ink"
            }
          >
            {t.role === "user" ? (
              <p className="whitespace-pre-wrap" style={{ color: "#ffffff", margin: 0 }}>{t.content}</p>
            ) : (
              <div className="chat-answer">
                <Markdown>{t.content}</Markdown>
                {t.policies && t.policies.length > 0 && (
                  <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-hairline-soft pt-2 text-[11px] text-ink-muted">
                    <span>参考条款：</span>
                    {t.policies.map((p) => (
                      <span key={p.clause} className="rounded bg-canvas px-2 py-0.5 font-mono">
                        {p.clause} {p.title}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
        {busy && (
          <div className="mr-auto max-w-xs rounded-xl border border-hairline bg-surface px-4 py-3 text-xs text-ink-muted">
            正在读取本店实时经营数据并生成建议…
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="merchant-error">
          {error}
        </p>
      )}

      <form onSubmit={submit} className="flex gap-2">
        <input
          className={inputClass}
          placeholder="输入库存、订单、退货或话术问题…"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={busy}
        />
        <Button type="submit" disabled={busy || !draft.trim()}>
          {busy ? "分析中…" : "发送"}
        </Button>
      </form>
      <details className="rounded-xl border border-hairline-soft bg-canvas/50 p-3">
        <summary className="cursor-pointer text-xs font-medium text-ink">门店长期 SOP 记忆（点击展开管理）</summary>
        <div className="mt-3"><MemoryPanel api={api} scope="merchant" compact /></div>
      </details>
    </section>
  );
}
