import { useEffect, useState } from "react";
import { type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { ErrorState, LoadingState } from "../../ui/States";
import { toast } from "../../ui/Toast";
import { A2ATranscript, type A2ANegotiation } from "../aftersales/A2ANegotiationPanel";

export function MerchantA2A({ api }: { api: Api }) {
  const [items, setItems] = useState<A2ANegotiation[]>();
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState("");

  async function load() {
    setError("");
    try {
      const res = await api("merchant/a2a/negotiations");
      setItems(res.items || []);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function confirm(id: string) {
    setBusyId(id);
    try {
      await api(`merchant/a2a/negotiations/${id}/confirm`, {
        note: "门店已复核 AP2 签名授权并安排技师/售后执行。",
      });
      toast("已确认执行该 A2A 协商方案");
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="merchant-panel space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h1>A2A 跨店协商</h1>
        <Button size="sm" variant="secondary" onClick={() => void load()}>
          刷新
        </Button>
      </div>
      {error ? (
        <ErrorState message={error} retry={() => void load()} />
      ) : !items ? (
        <LoadingState>正在读取 A2A 协商记录…</LoadingState>
      ) : !items.length ? (
        <p className="text-sm text-ink-muted">暂无买家 Agent 发起的跨店协商记录。</p>
      ) : (
        <div className="space-y-4">
          {items.map((neg) => (
            <article key={neg.id} className="space-y-3 rounded-lg border border-hairline bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <strong className="text-sm text-ink">{neg.product_name}</strong>
                  <span className="ml-2 tabular text-ink-muted">订单 {neg.order_sn} · 买家 {neg.owner}</span>
                </div>
                {["PROPOSED", "COUNTERED", "ACCEPTED"].includes(neg.state) && (
                  <Button size="sm" disabled={busyId === neg.id} onClick={() => void confirm(neg.id)}>
                    {busyId === neg.id ? "确认中…" : "确认执行方案"}
                  </Button>
                )}
              </div>
              <A2ATranscript neg={neg} hideStoreName />
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
