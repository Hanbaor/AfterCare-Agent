import { useEffect, useRef, useState } from "react";
import { type Api, type Enquiry, type Row, type Me } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, textLink } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState, LoadingState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";

export function OrderPicker({
  api,
  me,
  onChoose,
  onClose,
}: {
  api: Api;
  me: Me;
  onChoose: (value: Enquiry) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState(""),
    [query, setQuery] = useState({ keyword: "", page: 1 });
  const [rows, setRows] = useState<Row[]>([]),
    [total, setTotal] = useState<number | null>(null);
  const [revision, retry] = useState(0);
  const [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [opening, setOpening] = useState("");
  const seq = useRef(0);
  useEffect(() => {
    const id = ++seq.current;
    setLoading(true);
    setError("");
    const request =
      me.shop === "mall"
        ? api(
            "shopping/orders?" +
              new URLSearchParams({
                keyword: query.keyword,
                page: String(query.page),
              }),
          )
        : api("tools/search_orders", query).then((items) => ({
            items,
            total: null,
          }));
    request
      .then((r) => {
        if (id === seq.current) {
          setRows(r.items);
          setTotal(r.total);
        }
      })
      .catch((e) => {
        if (id === seq.current) setError(e.message);
      })
      .finally(() => {
        if (id === seq.current) setLoading(false);
      });
    return () => {
      seq.current++;
    };
  }, [query.keyword, query.page, me.shop, revision]);
  async function expand(order: Row) {
    setOpening(order.order_ref);
    setError("");
    try {
      const detail = await api("tools/get_order", {
        order_ref: order.order_ref,
      });
      setRows((prev) =>
        prev.map((r) =>
          r.order_ref === order.order_ref ? { ...r, items: detail.items } : r,
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setOpening("");
    }
  }
  return (
    <div className="chat-order-picker min-h-0 flex-1 space-y-3 overflow-y-auto bg-canvas p-4">
      <div className="picker-heading flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base">选择要咨询的商品</h3>
          <p className="mt-0.5 text-sm text-ink-muted">从本人订单中选择，客服会带上订单信息。</p>
        </div>
        <Button size="sm" variant="secondary" onClick={onClose} aria-label="关闭订单选择">
          返回对话
        </Button>
      </div>
      <form
        className="picker-search flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setQuery({ keyword: text.trim(), page: 1 });
        }}
      >
        <input
          className={cx(inputClass, "flex-1")}
          aria-label="在客服中搜索订单"
          placeholder="搜索商品名称或订单号"
          maxLength={80}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <Button type="submit" disabled={loading}>
          搜索
        </Button>
      </form>
      {error && (
        <div
          role="alert"
          className="care-error flex items-center gap-3 rounded-md bg-danger-soft px-3 py-2 text-sm text-danger"
        >
          <span className="flex-1">{error}</span>
          <Button size="sm" variant="danger" onClick={() => retry((v) => v + 1)}>
            重试
          </Button>
        </div>
      )}
      {loading && <LoadingState className="py-8">正在读取你的订单…</LoadingState>}
      {!loading && !error && !rows.length && (
        <EmptyState
          className="picker-empty"
          icon="orders"
          title={query.keyword ? "未找到对应订单" : "还没有购买记录"}
          description={
            query.keyword
              ? "试试商品名称，或核对是否使用了购买时的账号。"
              : "购买后的商品会显示在这里，也可以直接咨询政策。"
          }
          action={
            <Button variant="secondary" size="sm" onClick={onClose}>
              返回咨询
            </Button>
          }
        />
      )}
      {!loading &&
        rows.map((order) => (
          <div
            className="picker-order rounded-lg border border-hairline-soft bg-surface"
            key={order.order_ref}
          >
            <div className="picker-order-top flex items-center justify-between gap-3 border-b border-hairline-soft px-3 py-2.5 text-xs text-ink-muted">
              <span className="tabular truncate">
                {order.create_time
                  ? new Date(order.create_time).toLocaleDateString("zh-CN")
                  : "订单"}{" "}
                · 尾号 {String(order.order_sn).slice(-8)}
              </span>
              <StatusTag tone={toneForStatus(order.status)}>{order.status}</StatusTag>
            </div>
            {order.items ? (
              order.items.map((line: Row) => (
                <button
                  className="picker-product flex w-full items-center gap-3 p-3 text-left transition-colors hover:bg-canvas"
                  key={line.order_item_ref}
                  onClick={() =>
                    onChoose({
                      order: order.order_sn,
                      item: line.order_item_ref,
                      name: line.title,
                      sku: line.sku,
                      variantLabel: line.variant_label,
                    })
                  }
                >
                  <Art name={line.title} className="size-12" />
                  <span className="min-w-0 flex-1">
                    <strong className="block truncate text-sm font-medium">{line.title}</strong>
                    <small className="block truncate text-xs text-ink-muted">
                      {line.variant_label || line.sku} · {line.quantity} 件
                    </small>
                  </span>
                  <em className="flex items-center text-xs whitespace-nowrap text-ink-muted not-italic">
                    咨询此商品
                    <Icon name="chevronRight" className="size-3.5" />
                  </em>
                </button>
              ))
            ) : (
              <button
                className="picker-expand w-full p-3 text-sm font-medium transition-colors hover:bg-canvas disabled:opacity-40"
                disabled={!!opening}
                onClick={() => void expand(order)}
              >
                {opening === order.order_ref ? "正在读取商品…" : "查看订单商品"}
              </button>
            )}
          </div>
        ))}
      {!loading && (rows.length > 0 || query.page > 1) && (
        <div className="picker-pages flex items-center justify-between gap-3">
          <Button
            size="sm"
            variant="secondary"
            disabled={query.page === 1}
            onClick={() => setQuery((q) => ({ ...q, page: q.page - 1 }))}
          >
            上一页
          </Button>
          <span className="tabular text-xs text-ink-muted">
            第 {query.page} 页{total !== null ? " · 共 " + total + " 笔" : ""}
          </span>
          <Button
            size="sm"
            variant="secondary"
            disabled={total !== null ? query.page * 20 >= total : rows.length < 10}
            onClick={() => setQuery((q) => ({ ...q, page: q.page + 1 }))}
          >
            下一页
          </Button>
        </div>
      )}
      <a className={textLink + " picker-all"} href="/orders">
        查看全部订单与售后入口 →
      </a>
    </div>
  );
}
