import { useEffect, useState } from "react";
import { money, type Api, type Contact, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";
import { EmptyState, LoadingState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { Pagination, pillGroup, pillItem } from "../../ui/Tabs";
import { AgentMark } from "../../ui/Icon";
import ShinyText from "../../ui/reactbits/ShinyText";
import SpotlightCard from "../../ui/reactbits/SpotlightCard";
import { CatalogState } from "./catalog";

const initialParams = new URLSearchParams(location.search);

export function Orders({
  api,
  contact,
  shop,
}: {
  api: Api;
  contact: Contact;
  shop: string;
}) {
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
    <main className="store order-list mx-auto w-full max-w-4xl space-y-4 px-4 pt-6 pb-24 md:px-8 md:pt-10 lg:pb-16">
      <div className="collection-head flex items-end justify-between gap-3">
        <h1 className="text-headline md:text-title">我的订单</h1>
        <a className={textLink} href="/returns">
          退货 / 售后 ›
        </a>
      </div>
      <SpotlightCard
        theme="dark"
        spotlightColor="rgba(255, 86, 0, 0.3)"
        className="flex flex-wrap items-center gap-3 rounded-xl bg-inverse p-4 text-white md:px-5"
      >
        <AgentMark className="size-9 [&_svg]:size-5" />
        <p className="min-w-40 flex-1 text-sm">
          <ShinyText text="哪件商品有问题？" color="#ffffff" shineColor="#ff8a4c" speed={3} delay={2} />
          <span className="mt-0.5 block text-xs text-inverse-muted">
            直接告诉智能客服，它会查订单、核资格，你确认后才提交。
          </span>
        </p>
        <Button size="sm" variant="secondary" className="border-transparent" onClick={() => contact()}>
          问智能客服
        </Button>
      </SpotlightCard>
      <div className="flex flex-col gap-3 md:flex-row md:items-center">
        {shop === "mall" && (
          <nav className={cx(pillGroup, "order-tabs self-start")} aria-label="订单状态">
            {[
              ["all", "全部订单"],
              ["pickup", "待自提"],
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
            description="下单后，订单和售后入口都会显示在这里。"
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
                <Art name={line.title} className="size-16 md:size-20" />
                <div className="purchase-description min-w-0 flex-1">
                  <b className="block font-medium">{line.title}</b>
                  <small className="mt-0.5 block text-sm text-ink-muted">
                    规格 {line.variant_label || line.sku}
                  </small>
                  <span className="tabular block text-sm text-ink-muted">数量 {line.quantity}</span>
                </div>
                <div className="purchase-line-end flex w-full items-center justify-end gap-2 sm:w-auto">
                  {typeof line.amount_cents === "number" && (
                    <b className="tabular mr-auto font-semibold sm:mr-3">{money(line.amount_cents)}</b>
                  )}
                  <LinkButton
                    size="sm"
                    variant="secondary"
                    className="care-outline"
                    href={"/returns?apply=" + encodeURIComponent(line.order_item_ref)}
                  >
                    申请售后
                  </LinkButton>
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
                <Button
                  size="sm"
                  variant="ghost"
                  className="quiet -ml-2"
                  onClick={() => contact({ name: "订单咨询", order: o.order_sn })}
                >
                  联系订单客服
                </Button>
                {o.order_sn.startsWith("SW") && o.status === "待自提" && (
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
                    {working === o.order_ref ? "正在确认…" : "确认提货"}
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
    </main>
  );
}
