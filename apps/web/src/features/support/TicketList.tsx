import type { Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";
import { StatusTag } from "../../ui/StatusTag";
import { Count, pillItem } from "../../ui/Tabs";
import { formatTime, serviceLabels, ticketStates, ticketTones } from "./labels";

export function TicketList({
  operator,
  items,
  total,
  counts,
  cursor,
  loading,
  moreLoading,
  listError,
  selected,
  query,
  keyword,
  filter,
  serviceFilter,
  shopFilter,
  onQuery,
  onSearch,
  onFilter,
  onServiceFilter,
  onShopFilter,
  onRefresh,
  onLoadMore,
  onOpen,
  onClear,
  onNew,
}: {
  operator: boolean;
  items: Row[];
  total: number;
  counts: Record<string, number>;
  cursor: string | null;
  loading: boolean;
  moreLoading: boolean;
  listError: string;
  selected: string;
  query: string;
  keyword: string;
  filter: string;
  serviceFilter: string;
  shopFilter: string;
  onQuery: (value: string) => void;
  onSearch: () => void;
  onFilter: (value: string) => void;
  onServiceFilter: (value: string) => void;
  onShopFilter: (value: string) => void;
  onRefresh: () => void;
  onLoadMore: () => void;
  onOpen: (id: string) => void;
  onClear: () => void;
  onNew: () => void;
}) {
  const filtered = keyword || filter !== "ALL" || serviceFilter !== "ALL";
  return (
    <aside className={cx(cardClass, "support-list space-y-3 p-4")}>
      <div className="support-section-title flex items-center justify-between gap-3">
        <h2 className="text-base">{operator ? "待办服务" : "我的服务记录"}</h2>
        <Button
          size="sm"
          variant="ghost"
          className="quiet"
          disabled={loading || moreLoading}
          onClick={onRefresh}
        >
          刷新
        </Button>
      </div>
      <form
        className="support-search"
        onSubmit={(event) => {
          event.preventDefault();
          onSearch();
        }}
      >
        <label htmlFor="service-search" className="sr-only">
          查找服务记录
        </label>
        <div className="flex gap-2">
          <input
            id="service-search"
            className={cx(inputClass, "h-10! min-w-0 flex-1")}
            value={query}
            maxLength={80}
            placeholder="编号、问题或沟通内容"
            onChange={(event) => onQuery(event.target.value)}
          />
          <Button type="submit" size="sm" variant="secondary" className="h-10">
            搜索
          </Button>
        </div>
      </form>
      <div className={cx("support-select-filters grid gap-2", operator && "grid-cols-2")}>
        <label className="block text-xs text-ink-muted">
          <span className="mb-1 block">服务类型</span>
          <select
            className={cx(selectClass, "h-10!")}
            aria-label="筛选服务类型"
            value={serviceFilter}
            onChange={(event) => onServiceFilter(event.target.value)}
          >
            <option value="ALL">全部类型</option>
            {Object.entries(serviceLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {operator && (
          <label className="block text-xs text-ink-muted">
            <span className="mb-1 block">商店</span>
            <select
              className={cx(selectClass, "h-10!")}
              aria-label="筛选商店"
              value={shopFilter}
              onChange={(event) => onShopFilter(event.target.value)}
            >
              <option value="">全部商店</option>
              <option value="mall">CC Shop</option>
              <option value="reference">独立参考商店</option>
            </select>
          </label>
        )}
      </div>
      <div className="support-filters grid grid-cols-4 gap-1 rounded-lg bg-surface-2 p-1" aria-label="工单状态">
        {[
          ["ALL", "全部"],
          ["OPEN", "待受理"],
          ["IN_PROGRESS", "处理中"],
          ["RESOLVED", "已结束"],
        ].map(([v, label]) => (
          <button
            key={v}
            className={cx(pillItem, "flex h-auto! flex-col items-center gap-0.5 rounded-md! px-0! py-1.5 text-xs! [&>i]:ml-0!")}
            aria-pressed={filter === v}
            onClick={() => onFilter(v)}
          >
            {label}
            {counts[v] !== undefined && <Count>{v === "IN_PROGRESS" ? (counts.IN_PROGRESS ?? 0) + (counts.IN_REVIEW ?? 0) : counts[v]}</Count>}
          </button>
        ))}
      </div>
      {listError && (
        <ErrorState
          className="support-error"
          message={listError}
          retry={onRefresh}
          retryLabel="重新读取列表"
        />
      )}
      {loading ? (
        <LoadingState className="py-10">正在读取服务记录…</LoadingState>
      ) : !items.length ? (
        <EmptyState
          className="support-empty py-10"
          icon="message"
          title={
            listError
              ? "服务记录暂时无法读取"
              : filtered
                ? "没有符合条件的服务记录"
                : "这里还没有服务记录"
          }
          description="可按工单编号、问题或历史沟通内容查询。"
          action={
            filtered ? (
              <Button size="sm" variant="secondary" className="quiet" onClick={onClear}>
                清除筛选
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="support-case-list -mx-1 max-h-[34rem] space-y-1 overflow-y-auto px-1">
          {items.map((r) => (
            <button
              className={cx(
                "support-case block w-full rounded-md p-3 text-left transition-colors",
                selected === r.id ? "active bg-canvas ring-1 ring-ink" : "hover:bg-canvas",
              )}
              key={r.id}
              onClick={() => onOpen(r.id)}
            >
              <span className="flex items-center justify-between gap-2">
                <b className="text-sm font-medium">{serviceLabels[r.category] || "人工咨询"}</b>
                <StatusTag tone={ticketTones[r.status]} data-state={r.status}>
                  {ticketStates[r.status]}
                </StatusTag>
              </span>
              <p className="mt-1 line-clamp-2 text-sm text-ink-muted">{r.subject}</p>
              {r.latest_message && (
                <p className="case-message-preview mt-1 truncate text-xs text-ink-subtle">
                  {r.latest_role === "operator" ? "客服：" : operator ? "顾客：" : "我："}
                  {r.latest_message}
                </p>
              )}
              <small className="tabular mt-1.5 block text-xs break-all text-ink-subtle">
                <span className="case-reference">编号 {String(r.id).slice(0, 8).toUpperCase()}</span>
                {" · "}创建 {formatTime(r.created)}
                {operator ? " · " + r.owner + " / " + r.shop : ""}
              </small>
            </button>
          ))}
        </div>
      )}
      {!loading && !listError && (
        <small className="support-list-note tabular block text-center text-xs text-ink-subtle">
          已显示 {items.length} / {total} 条 · 按创建时间从新到旧
        </small>
      )}
      {cursor && !loading && (
        <Button
          variant="secondary"
          size="sm"
          className="support-load-more w-full"
          disabled={moreLoading}
          onClick={onLoadMore}
        >
          {moreLoading ? "正在加载…" : "加载更多服务记录"}
        </Button>
      )}
      {!operator && (
        <Button className="support-new w-full" onClick={onNew}>
          <Icon name="plus" className="size-4" />
          发起新的咨询
        </Button>
      )}
    </aside>
  );
}
