import { QuickVisionInspect } from "../support/VisionInspectCard";
import { useEffect, useRef, useState } from "react";
import { dateText, type Api, type Row } from "../../lib/types";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { ErrorState, LoadingState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { Count, pillGroup, pillItem } from "../../ui/Tabs";
import { ItemSummary, MemberFrame, phase, SalesEmpty } from "./shared";

/** Where an application sits between registration and the merchant's final answer. */
function RecordProgress({ status }: { status: string }) {
  const steps = ["已登记", "商家审核", status === "商家已拒绝" ? "已拒绝" : "处理完成"];
  const at = ["处理完成", "商家已拒绝"].includes(status) ? 2 : status === "退货中" ? 1 : 0;
  return (
    <ol className="mt-4 flex items-center gap-1.5" aria-label={"处理进度：" + steps[at]}>
      {steps.map((step, i) => (
        <li key={step} className="flex-1">
          <i
            className={cx(
              "block h-1 rounded-full transition-colors",
              i <= at ? (status === "商家已拒绝" && i === 2 ? "bg-danger" : "bg-ink") : "bg-surface-2",
            )}
          />
          <span className={cx("mt-1.5 block text-xs", i === at ? "font-medium text-ink" : "text-ink-subtle")}>
            {step}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function SalesList({ api, showVision = false }: { api: Api; showVision?: boolean }) {
  const params = new URLSearchParams(location.search);
  const [kind, setKind] = useState(
    params.get("kind") === "tasks" || params.get("status") === "todo"
      ? "tasks"
      : "applications",
  );
  const [filter, setFilter] = useState(
    ["all", "todo", "progress", "done"].includes(params.get("status") || "")
      ? params.get("status")!
      : "all",
  );
  const [query, setQuery] = useState(params.get("q") || "");
  const [keyword, setKeyword] = useState(query);
  const [items, setItems] = useState<Row[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [total, setTotal] = useState(0);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [moreLoading, setMoreLoading] = useState(false);
  const seq = useRef(0);
  async function load(next?: string) {
    const id = ++seq.current;
    next ? setMoreLoading(true) : setLoading(true);
    setError("");
    try {
      const search = new URLSearchParams({
        kind,
        keyword,
        status: filter,
        limit: "20",
      });
      if (next) search.set("cursor", next);
      const result = await api("after-sales-page?" + search);
      if (id !== seq.current) return;
      const rows = result.items.map((r: Row) =>
        kind === "tasks"
          ? {
              id: r.action_ref,
              type: "draft",
              title: r.proposal.title,
              sku: r.proposal.sku,
              variant_label: r.proposal.variant_label,
              quantity: r.proposal.quantity,
              amount_cents: r.proposal.amount_cents,
              status: phase[r.state] || "需要核对",
              state: r.state,
              created: r.created,
              todo: r.state === "WAITING_APPROVAL",
              done: ["EXPIRED", "CANCELLED", "REJECTED"].includes(r.state),
              href: "/confirm/" + r.action_ref,
              action:
                r.state === "WAITING_APPROVAL" ? "核对并确认" : "查看任务",
            }
          : {
              ...r,
              id: r.application_ref,
              type: "application",
              done: ["处理完成", "商家已拒绝"].includes(r.status),
              href:
                "/returns?application=" + encodeURIComponent(r.application_ref),
              action: "查看详情",
            },
      );
      setItems((previous) =>
        next
          ? [
              ...new Map(
                [...previous, ...rows].map((row) => [row.id, row]),
              ).values(),
            ]
          : rows,
      );
      setCounts(result.counts);
      setTotal(result.total);
      setCursor(result.next_cursor);
    } catch (e) {
      if (id === seq.current) setError((e as Error).message);
    } finally {
      if (id === seq.current) {
        setLoading(false);
        setMoreLoading(false);
      }
    }
  }
  useEffect(() => {
    setItems([]);
    setCounts({});
    setTotal(0);
    setCursor(null);
    void load();
    const search = new URLSearchParams({ kind, status: filter });
    if (keyword) search.set("q", keyword);
    history.replaceState(null, "", "/returns?" + search);
    return () => {
      seq.current++;
    };
  }, [kind, filter, keyword]);
  const sourceTab =
    "h-10 border-b-2 border-transparent px-1 text-sm font-medium text-ink-muted transition-colors hover:text-ink aria-pressed:border-ink aria-pressed:text-ink";
  return (
    <MemberFrame title="退款 / 售后" current="returns">
      <div className="care-intro flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base">查看申请，跟进处理</h2>
          <p className="mt-0.5 text-sm text-ink-muted">
            申请是否登记、商家是否处理完成，都可以在这里核对。
          </p>
        </div>
        <LinkButton className="care-primary" href="/orders">
          申请售后
        </LinkButton>
      </div>
      <nav
        className="sales-sources flex items-center gap-6 border-b border-hairline"
        aria-label="售后记录类型"
      >
        <button
          className={sourceTab}
          aria-pressed={kind === "applications"}
          onClick={() => {
            setKind("applications");
            setFilter("all");
          }}
        >
          商城申请
        </button>
        <button
          className={sourceTab}
          aria-pressed={kind === "tasks"}
          onClick={() => {
            setKind("tasks");
            setFilter("all");
          }}
        >
          办理任务
        </button>
        <a className="ml-auto flex items-center gap-1 text-sm text-ink-muted hover:text-ink" href="/support">
          人工服务记录 <Icon name="link" className="size-3.5" />
        </a>
      </nav>
      <div className="care-list-panel space-y-4">
        <p className="sales-source-note text-sm text-ink-muted">
          {kind === "tasks"
            ? "查看待确认、结果待核对和已结束的方案；成功登记的申请显示在「商城申请」。"
            : "这里是商城已经登记的退货申请；尚未提交的方案和未决操作在「办理任务」。"}
        </p>
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className={cx(pillGroup, "care-tabs self-start")} role="tablist" aria-label="售后记录状态">
            {[
              ["all", "全部"],
              ...(kind === "tasks" ? [["todo", "待我确认"]] : []),
              ["progress", "处理中"],
              ["done", "已结束"],
            ].map(([key, label]) => (
              <button
                key={key}
                role="tab"
                className={pillItem}
                aria-selected={filter === key}
                onClick={() => setFilter(key)}
              >
                {label}
                {counts[key] !== undefined && <Count>{counts[key]}</Count>}
              </button>
            ))}
          </div>
          <form
            className="care-search flex flex-1 gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (keyword === query.trim()) void load();
              else setKeyword(query.trim());
            }}
          >
            <input
              className={cx(inputClass, "min-w-0 flex-1")}
              aria-label="搜索售后记录"
              placeholder="商品名称 / 申请编号 / 订单号"
              maxLength={80}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Button type="submit" variant="secondary" disabled={loading}>
              查询
            </Button>
            <Button
              variant="ghost"
              className="px-3"
              onClick={() => void load()}
              disabled={loading || moreLoading}
            >
              刷新
            </Button>
          </form>
        </div>
        {error && <ErrorState message={error} retry={() => void load()} className="care-error" />}
        {loading && !items.length ? (
          <LoadingState className="care-loading">正在读取你的售后记录…</LoadingState>
        ) : !items.length && !error ? (
          <div className={cardClass}>
            <SalesEmpty
              message={
                keyword || filter !== "all"
                  ? "没有符合条件的记录"
                  : kind === "tasks"
                    ? "目前没有办理任务"
                    : "暂时没有已登记的申请"
              }
            />
          </div>
        ) : (
          <div className="space-y-3">
            {items.map((r) => (
              <article className={cx(cardClass, "care-record p-5")} key={r.type + r.id}>
                <div className="care-record-top mb-4 flex items-center justify-between gap-3">
                  <span className="flex items-center gap-1.5 text-xs text-ink-muted">
                    <Icon name="orders" className="size-3.5" />
                    {kind === "tasks" ? "办理任务" : "商城申请"}
                  </span>
                  <StatusTag tone={r.todo ? "agent" : r.done ? "neutral" : toneForStatus(r.status)}>
                    {r.status}
                  </StatusTag>
                </div>
                <ItemSummary p={r} />
                {r.type === "application" && <RecordProgress status={r.status} />}
                <div className="care-record-bottom mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-hairline-soft pt-4">
                  <div className="sales-record-meta min-w-0 space-y-0.5 text-xs text-ink-muted">
                    <small className="tabular block text-xs">
                      {r.type === "application"
                        ? "申请编号：" + r.id
                        : "任务编号：" + String(r.id).slice(0, 8).toUpperCase()}
                      {(r.created_at || r.created) && (
                        <> · {dateText(r.created_at || r.created)}</>
                      )}
                    </small>
                    {r.order_sn && <small className="block text-xs break-all">订单 {r.order_sn}</small>}
                    {r.type === "draft" && (
                      <small className="block text-xs">
                        {["UNKNOWN", "SUBMITTING", "NEEDS_REVIEW"].includes(r.state)
                          ? "结果尚未核实，请打开原任务核对，勿重复申请"
                          : r.todo
                            ? "核对并确认后才会提交"
                            : "查看此方案的处理记录"}
                      </small>
                    )}
                  </div>
                  <LinkButton
                    size="sm"
                    variant={r.todo ? "primary" : "secondary"}
                    className={r.todo ? "care-primary" : "care-outline"}
                    href={r.href}
                  >
                    {r.action}
                  </LinkButton>
                </div>
              </article>
            ))}
          </div>
        )}
        {!loading && !error && (
          <p className="sales-page-summary tabular text-center text-xs text-ink-muted">
            已显示 {items.length} / {total} 条 ·{" "}
            {kind === "tasks" ? "按方案保存时间排列" : "按申请编号排列"}
          </p>
        )}
        {cursor && !loading && (
          <Button
            variant="secondary"
            className="sales-load-more mx-auto flex"
            disabled={moreLoading}
            onClick={() => void load(cursor)}
          >
            {moreLoading ? "正在加载…" : "加载更多记录"}
          </Button>
        )}
      </div>
      {showVision && (
        <div className="pt-2 pb-4">
          <QuickVisionInspect api={api} />
        </div>
      )}
      <p className="care-footnote text-xs text-ink-muted">
        申请登记、商家审核和退款到账是不同阶段，请以对应的处理结果为准。
      </p>
    </MemberFrame>
  );
}
