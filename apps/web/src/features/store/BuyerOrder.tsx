import { useEffect, useState } from "react";
import { dateText, money, type Api, type Contact } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { Card, DetailList } from "../../ui/Card";
import { ErrorState, LoadingState } from "../../ui/States";
import { StatusTag } from "../../ui/StatusTag";
import { MemberFrame, StatusBanner } from "../aftersales/shared";
import { orderState, pickupState, type OrderInfo } from "./orderInfo";
import { ShippingTimeline, type TrackingInfo } from "./ShippingTimeline";
import { BuyerOrderA2A } from "../aftersales/A2ANegotiationPanel";

export function BuyerOrder({ api, contact, refId }: { api: Api; contact: Contact; refId: string }) {
  const [order, setOrder] = useState<OrderInfo>();
  const [tracking, setTracking] = useState<TrackingInfo>();
  const [storeLocs, setStoreLocs] = useState<{ store_id: string; name: string; address: string; hours: string; amap_nav_url: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(confirm = false) {
    setBusy(true);
    setError("");
    try {
      if (confirm) await api("shopping/pickup/" + refId, {});
      const nextOrder = await api("shopping/orders/" + refId);
      setOrder(nextOrder);
      if (nextOrder?.fulfillment_mode === "shipping") {
        api("shipping/orders/" + refId + "/tracking").then(setTracking).catch(() => {});
      } else {
        api("shipping/stores").then((r) => setStoreLocs(r.items || [])).catch(() => {});
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => { void load(); }, [refId]);

  const isShipping = order?.fulfillment_mode === "shipping";
  const current = order && ((order.pickup || isShipping) && [2, 3].includes(order.raw_status)
    ? isShipping
      ? (order.raw_status === 3 ? "已签收" : order.pickup_ready ? "已发货 · 待签收" : "调校打包中")
      : pickupState(order.raw_status, order.pickup_ready)
    : orderState[order.raw_status] || "待核对");

  return <MemberFrame title="订单详情" current="orders" back="/orders">
    {error && <ErrorState message={error} retry={() => void load()} />}
    {!order ? !error && <LoadingState>正在读取订单详情</LoadingState> : <>
      <div className="mb-1"><a href="/orders" className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted hover:text-ink">← 返回订单列表</a></div>
      <StatusBanner title={current} icon="orders"
        tone={order.raw_status === 3 ? "success" : "neutral"}
        action={<div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void load()}>刷新订单</Button>
          {(order.pickup || isShipping) && order.raw_status === 2 && order.pickup_ready &&
            <Button size="sm" disabled={busy} onClick={() => void load(true)}>{isShipping ? "确认收货" : "确认提货"}</Button>}
        </div>}>
        {(order.pickup || isShipping) && order.raw_status === 2 && (
          <p>
            {isShipping
              ? (order.pickup_ready ? "包裹已发出，验货无误后点击确认收货。" : "商家备货中，发货后更新运单号。")
              : (order.pickup_ready ? "已备货完成，可到店验琴并确认提货。" : "商家备货中，进度见下方。")}
          </p>
        )}
      </StatusBanner>
      {isShipping && tracking && (
        <Card>
          <h2 className="mb-3 text-base font-semibold">物流轨迹</h2>
          <ShippingTimeline tracking={tracking} />
        </Card>
      )}
      {order.sections.map((section) => <Card key={section.store_id ?? "platform"} className="order-shop-card">
        <div className="order-shop-title">
          <h2>{section.store_id ? <a className={textLink} href={"/shops/" + section.store_id}>{section.store_name}</a> : section.store_name}</h2>
          {(order.pickup || isShipping) && <StatusTag tone={section.ready ? "success" : "warning"}>
            {isShipping
              ? (order.raw_status === 3 ? "已签收" : section.ready ? "已发货" : "待发货")
              : (order.raw_status === 3 ? "已提货" : section.ready ? "已调校备货" : "调校备货中")}
          </StatusTag>}
        </div>
        {order.pickup && (() => {
          const st = storeLocs.find((s) => s.store_id === section.store_id || s.name === section.store_name);
          return st ? (
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-md border border-hairline-soft bg-canvas px-3 py-2 text-xs">
              <div className="min-w-0">
                <span className="font-medium text-ink">自提地址：{st.address}</span>
                <span className="ml-2 text-ink-muted">({st.hours})</span>
              </div>
              {st.amap_nav_url && (
                <a href={st.amap_nav_url} target="_blank" rel="noreferrer" className="shrink-0 font-medium text-ink hover:underline">
                  导航 ↗
                </a>
              )}
            </div>
          ) : null;
        })()}
                {(section.buyer_note || section.ready_at) && <p className="order-ready-note">
          {[section.ready_at ? dateText(section.ready_at) : "", section.buyer_note].filter(Boolean).join(" · ")}
        </p>}
        <ul className="order-detail-items">
          {section.items.map((line) => <li key={line.order_item_ref}>
            <Art name={line.title} src={line.image_url} eager className="size-14" />
            <div className="min-w-0">
              {line.product_id
                ? <a className={textLink} href={"/products/" + line.product_id}>{line.title}</a>
                : <strong>{line.title}</strong>}
              <small>{line.variant_label} · <span className="whitespace-nowrap">共 {line.quantity} 件</span></small>
            </div>
            <b className="tabular">{money(line.amount_cents)}</b>
            <div className="order-item-actions flex flex-wrap justify-end gap-2">
              {order.raw_status === 3 && line.product_id && (
                <LinkButton href={"/products/" + line.product_id + "#reviews"} variant="secondary" size="sm">
                  去评价
                </LinkButton>
              )}
              <LinkButton href={"/returns?apply=" + encodeURIComponent(line.order_item_ref)} variant="secondary" size="sm">
                申请售后
              </LinkButton>
              <Button variant="ghost" size="sm" onClick={() => contact({
                item: line.order_item_ref,
                order: order.order_sn,
                name: line.title,
                sku: line.sku,
                variantLabel: line.variant_label,
              })}>售后咨询</Button>
            </div>
          </li>)}
        </ul>
      </Card>)}
      <Card>
        <h2 className="mb-4 text-card">订单信息</h2>
        <DetailList rows={[
          ["订单编号", order.order_sn, "tabular"],
          ["下单时间", dateText(order.create_time ?? undefined) || "待核对"],
          ["履约方式", isShipping ? `防震专递 · ${order.delivery_company || "待发货"}` : order.pickup ? "到店试音自提" : order.delivery_company || "待核对"],
          ...(order.delivery_sn ? [["快递运单号", order.delivery_sn, "tabular font-medium"] as [string, string, string]] : []),
          ...(isShipping && order.receiver_name ? [["收件信息", `${order.receiver_name} ${order.receiver_phone || ""} · ${order.receiver_detail_address || ""}`] as [string, string]] : []),
          ...(order.buyer_order_note ? [["调校备注", order.buyer_order_note] as [string, string]] : []),
          ...(order.receive_time ? [["确认收货时间", dateText(order.receive_time)] as [string, string]] : []),
          ["运费", tracking?.freight_cents ? money(tracking.freight_cents) : "免运费", "tabular"],
          ["实付金额", money(order.paid_cents ?? null), "tabular font-semibold"],
        ]} />
      </Card>
      {[2, 3].includes(order.raw_status) && <BuyerOrderA2A api={api} orderRef={order.order_ref} />}
      <div className="flex justify-end pb-4">
        <Button variant="secondary" onClick={() => contact({ name: "订单咨询", order: order.order_sn })}>联系订单客服</Button>
      </div>
    </>}
  </MemberFrame>;
}
