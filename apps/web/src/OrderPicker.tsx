import { useEffect, useRef, useState } from "react";
import { Art } from "./Art";
import { type Api, type Enquiry, type Row, type Me } from "./retail-types";
import { ShopIcon } from "./ShopNav";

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
    <div className="chat-order-picker">
      <div className="picker-heading">
        <div>
          <h3>选择要咨询的商品</h3>
          <p>从本人订单中选择，客服会带上订单信息。</p>
        </div>
        <button onClick={onClose} aria-label="关闭订单选择">
          返回对话
        </button>
      </div>
      <form
        className="picker-search"
        onSubmit={(e) => {
          e.preventDefault();
          setQuery({ keyword: text.trim(), page: 1 });
        }}
      >
        <ShopIcon name="search" />
        <input
          aria-label="在客服中搜索订单"
          placeholder="搜索商品名称或订单号"
          maxLength={80}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button disabled={loading}>搜索</button>
      </form>
      {error && (
        <div role="alert" className="care-error">
          {error}
          <button className="quiet" onClick={() => retry((v) => v + 1)}>
            重试
          </button>
        </div>
      )}
      {loading && <p role="status">正在读取你的订单…</p>}
      {!loading && !error && !rows.length && (
        <div className="picker-empty">
          <ShopIcon name="orders" />
          <h3>{query.keyword ? "未找到对应订单" : "还没有购买记录"}</h3>
          <p>
            {query.keyword
              ? "试试商品名称，或核对是否使用了购买时的账号。"
              : "购买后的商品会显示在这里，也可以直接咨询政策。"}
          </p>
          <button onClick={onClose}>返回咨询</button>
        </div>
      )}
      {!loading &&
        rows.map((order) => (
          <div className="picker-order" key={order.order_ref}>
            <div className="picker-order-top">
              <span>
                {order.create_time
                  ? new Date(order.create_time).toLocaleDateString("zh-CN")
                  : "订单"}{" "}
                · 尾号 {String(order.order_sn).slice(-8)}
              </span>
              <b>{order.status}</b>
            </div>
            {order.items ? (
              order.items.map((line: Row) => (
                <button
                  className="picker-product"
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
                  <Art name={line.title} />
                  <span>
                    <strong>{line.title}</strong>
                    <small>
                      {line.variant_label || line.sku} · {line.quantity} 件
                    </small>
                  </span>
                  <em>咨询此商品 ›</em>
                </button>
              ))
            ) : (
              <button
                className="picker-expand"
                disabled={!!opening}
                onClick={() => void expand(order)}
              >
                {opening === order.order_ref ? "正在读取商品…" : "查看订单商品"}
              </button>
            )}
          </div>
        ))}
      {!loading && (rows.length > 0 || query.page > 1) && (
        <div className="picker-pages">
          <button
            disabled={query.page === 1}
            onClick={() => setQuery((q) => ({ ...q, page: q.page - 1 }))}
          >
            上一页
          </button>
          <span>
            第 {query.page} 页{total !== null ? " · 共 " + total + " 笔" : ""}
          </span>
          <button
            disabled={
              total !== null ? query.page * 20 >= total : rows.length < 10
            }
            onClick={() => setQuery((q) => ({ ...q, page: q.page + 1 }))}
          >
            下一页
          </button>
        </div>
      )}
      <a className="picker-all" href="/orders">
        查看全部订单与售后入口 →
      </a>
    </div>
  );
}
