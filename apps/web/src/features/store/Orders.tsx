import { useEffect, useState } from "react";
import { money, type Api, type Contact, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";
import { EmptyState, LoadingState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { Pagination, pillGroup, pillItem } from "../../ui/Tabs";
import { MemberFrame } from "../aftersales/shared";
import { BuyerOrder } from "./BuyerOrder";
import { CatalogState } from "./catalog";

const initialParams = new URLSearchParams(location.search);
type OrdersProps = { api: Api; contact: Contact; shop: string };

export function Orders(props: OrdersProps) {
  const detail = initialParams.get("detail");
  return detail && props.shop === "mall"
    ? <BuyerOrder api={props.api} contact={props.contact} refId={detail} />
    : <OrderList {...props} />;
}

function OrderList({ api, contact, shop }: OrdersProps) {
  const [orders, setOrders] = useState<Row[]>(),
    [total, setTotal] = useState(0),
    [page, setPage] = useState(1);
  const [query, setQuery] = useState(initialParams.get("number") || ""),
    [keyword, setKeyword] = useState(query);
  const [status, setStatus] = useState(
    ["pickup", "completed"].includes(initialParams.get("status") || "")
      ? initialParams.get("status")!
      : "all",
  );
  const [error, setError] = useState(""),
    [revision, refresh] = useState(0),
    [working, setWorking] = useState("");
  useEffect(() => {
    let active = true;
    setError("");
    setOrders(undefined);
    async function read() {
      try {
        if (shop === "mall") {
          const result = await api(
            "shopping/orders?" +
              new URLSearchParams({
                keyword,
                page: String(page),
                state: status,
              }),
          );
          if (active) {
            setOrders(result.items);
            setTotal(result.total);
          }
        } else {
          const rows = await api("tools/search_orders", { keyword, page });
          const details = await Promise.all(
            rows.map((o: Row) =>
              api("tools/get_order", { order_ref: o.order_ref }),
            ),
          );
          if (active) {
            setOrders(details);
            setTotal(
              rows.length === 10
                ? page * 10 + 1
                : (page - 1) * 10 + rows.length,
            );
          }
        }
      } catch (e) {
        if (active) setError((e as Error).message);
      }
    }
    void read();
    return () => {
      active = false;
    };
  }, [keyword, page, status, revision, shop]);
  return (
    <MemberFrame title="我的订单" current="orders" back="/account">
      <div className="store order-list space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center">
        {shop === "mall" && (
          <nav className={cx(pillGroup, "order-tabs self-start")} aria-label="订单状态">
            {[
              ["all", "全部订单"],
              ["pickup", "待收货 / 自提"],
              ["completed", "已完成"],
            ].map(([value, label]) => (
              <button
                key={value}
                className={pillItem}
                aria-pressed={status === value}
                onClick={() => {
                  setStatus(value);
                  setPage(1);
                }}
              >
                {label}
              </button>
            ))}
          </nav>
        )}
        <form
          className="order-search flex flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            setKeyword(query.trim());
            refresh((n) => n + 1);
          }}
        >
          <input
            className={cx(inputClass, "min-w-0 flex-1")}
            aria-label="查找订单"
            maxLength={80}
            placeholder="商品名称 / 订单号"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <Button type="submit" variant="secondary">
            查询
          </Button>
        </form>
      </div>
      {error ? (
        <CatalogState error={error} retry={() => refresh((n) => n + 1)} />
      ) : !orders ? (
        <LoadingState>正在查询本人订单…</LoadingState>
      ) : !orders.length ? (
        <div className={cx(cardClass, "empty-bag")}>
          <EmptyState
            icon="orders"
            title="这里还没有订单"
            description="下单后会显示在这里。"
            action={<LinkButton href="/">去逛商城</LinkButton>}
          />
        </div>
      ) : (
        orders.map((o) => (
          <article className={cx(cardClass, "purchase overflow-hidden")} key={o.order_ref}>
            <div className="purchase-top flex items-center justify-between gap-3 border-b border-hairline-soft px-4 py-3 md:px-5">
              <div className="flex min-w-0 flex-wrap items-baseline gap-x-3 text-xs text-ink-muted">
                <small className="tabular text-xs">
                  {o.create_time
                    ? new Date(o.create_time).toLocaleDateString("zh-CN")
                    : "时间待核实"}
                </small>
                <b className="tabular max-w-full truncate font-normal" title={o.order_sn}>
                  订单 {o.order_sn}
                </b>
              </div>
              <StatusTag tone={toneForStatus(o.status)}>{o.status}</StatusTag>
            </div>
            {(o.items || []).map((line: Row) => (
              <div
                className="purchase-line flex flex-wrap items-center gap-x-4 gap-y-3 border-b border-hairline-soft p-4 md:px-5"
                key={line.order_item_ref}
              >
                <Art name={line.title} src={line.image_url} eager className="size-16 md:size-20" />
                <div className="purchase-description min-w-0 flex-1">
                  <b className="block font-medium">{line.title}</b>
                  <small className="mt-0.5 block text-sm text-ink-muted">
                    规格 {line.variant_label && !/^AC-SKU-/i.test(String(line.variant_label)) ? line.variant_label : (line.sku && !/^AC-SKU-/i.test(String(line.sku)) ? line.sku : "标准规格")}
                  </small>
                  <span className="tabular block text-sm text-ink-muted">数量 {line.quantity}</span>
                </div>
                <div className="purchase-line-end flex w-full items-center justify-end gap-2 sm:w-auto">
                  {typeof line.amount_cents === "number" && (
                    <b className="tabular mr-auto font-semibold sm:mr-3">{money(line.amount_cents)}</b>
                  )}
                  {!["待付款", "待发货", "备货中", "已关闭", "已取消", "无效"].includes(o.status) && (
                    <LinkButton
                      size="sm"
                      variant="secondary"
                      className="care-outline"
                      href={"/returns?apply=" + encodeURIComponent(line.order_item_ref)}
                    >
                      申请售后
                    </LinkButton>
                  )}
                  <Button
                    size="sm"
                    variant="secondary"
                    className="quiet"
                    onClick={() =>
                      contact({
                        name: line.title,
                        sku: line.sku,
                        variantLabel: line.variant_label,
                        order: o.order_sn,
                        item: line.order_item_ref,
                      })
                    }
                  >
                    问这件商品
                  </Button>
                </div>
              </div>
            ))}
            <div className="purchase-bottom flex flex-wrap items-center justify-between gap-3 px-4 py-3 md:px-5">
              <div className="flex gap-2">
                {shop === "mall" && <LinkButton size="sm" variant="secondary"
                  href={"/orders?detail=" + encodeURIComponent(o.order_ref)}>订单详情</LinkButton>}
                <Button
                  size="sm"
                  variant="ghost"
                  className="quiet -ml-2"
                  onClick={() => contact({ name: "订单咨询", order: o.order_sn })}
                >
                  联系订单客服
                </Button>
                {o.order_sn.startsWith("SW") && (o.status === "待自提" || o.status === "已发货 · 待签收") && (
                  <Button
                    size="sm"
                    disabled={!!working}
                    onClick={async () => {
                      setWorking(o.order_ref);
                      try {
                        await api("shopping/pickup/" + o.order_ref, {});
                        refresh((n) => n + 1);
                      } catch (e) {
                        setError((e as Error).message);
                      } finally {
                        setWorking("");
                      }
                    }}
                  >
                    {working === o.order_ref ? "正在确认…" : o.status === "已发货 · 待签收" ? "确认收货" : "确认提货"}
                  </Button>
                )}
              </div>
              <div className="purchase-total tabular text-sm text-ink-muted">
                共 {(o.items || []).reduce((n: number, line: Row) => n + line.quantity, 0)} 件商品
                {typeof o.amount_cents === "number" && (
                  <span className="ml-3">
                    合计 <strong className="text-base font-semibold text-ink">{money(o.amount_cents)}</strong>
                  </span>
                )}
              </div>
            </div>
          </article>
        ))
      )}
      <Pagination
        className="pt-2"
        summary={"第 " + page + " 页 · 共 " + total + " 笔"}
        canPrev={page !== 1}
        canNext={page * 10 < total}
        onPrev={() => setPage(page - 1)}
        onNext={() => setPage(page + 1)}
      />
      </div>
    </MemberFrame>
  );
}
