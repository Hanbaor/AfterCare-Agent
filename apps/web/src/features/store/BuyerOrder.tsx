import { useEffect, useState } from "react";
import { dateText, money, type Api, type Contact } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { Card, DetailList } from "../../ui/Card";
import { ErrorState, LoadingState } from "../../ui/States";
import { StatusTag } from "../../ui/StatusTag";
import { MemberFrame, StatusBanner } from "../aftersales/shared";
import { orderState, pickupState, type OrderInfo } from "./orderInfo";

export function BuyerOrder({ api, contact, refId }: { api: Api; contact: Contact; refId: string }) {
  const [order, setOrder] = useState<OrderInfo>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(confirm = false) {
    setBusy(true);
    setError("");
    try {
      if (confirm) await api("shopping/pickup/" + refId, {});
      setOrder(await api("shopping/orders/" + refId));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => { void load(); }, [refId]);

  const current = order && (order.pickup && [2, 3].includes(order.raw_status)
    ? pickupState(order.raw_status, order.pickup_ready)
    : orderState[order.raw_status] || "待核对");

  return <MemberFrame title="订单详情" current="orders" back="/orders">
    {error && <ErrorState message={error} retry={() => void load()} />}
    {!order ? !error && <LoadingState>正在读取订单详情</LoadingState> : <>
      <StatusBanner title={current} icon="orders"
        tone={order.raw_status === 3 ? "success" : "neutral"}
        action={<div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void load()}>刷新订单</Button>
          {order.pickup && order.raw_status === 2 && order.pickup_ready &&
            <Button size="sm" disabled={busy} onClick={() => void load(true)}>确认提货</Button>}
        </div>}>
        {order.pickup && order.raw_status === 2 && (
          <p>{order.pickup_ready ? "各乐器行均已完成出货调校与备货，请到店试音验货后点击确认提货。" : "部分乐器行正在调校备货，各店实时进度见下方清单。"}</p>
        )}
      </StatusBanner>
      {order.sections.map((section) => <Card key={section.store_id ?? "platform"} className="order-shop-card">
        <div className="order-shop-title">
          <h2>{section.store_id ? <a className={textLink} href={"/shops/" + section.store_id}>{section.store_name}</a> : section.store_name}</h2>
          {order.pickup && <StatusTag tone={section.ready ? "success" : "warning"}>
            {order.raw_status === 3 ? "已提货" : section.ready ? "已调校备货" : "调校备货中"}
          </StatusTag>}
        </div>
        {(section.buyer_note || section.ready_at) && <p className="order-ready-note">
          {[section.ready_at ? dateText(section.ready_at) : "", section.buyer_note].filter(Boolean).join(" · ")}
        </p>}
        <ul className="order-detail-items">
          {section.items.map((line) => <li key={line.order_item_ref}>
            <Art name={line.title} src={line.image_url} className="size-14" />
            <div className="min-w-0">
              {line.product_id
                ? <a className={textLink} href={"/products/" + line.product_id}>{line.title}</a>
                : <strong>{line.title}</strong>}
              <small>{line.variant_label} · 共 {line.quantity} 件</small>
            </div>
            <b className="tabular">{money(line.amount_cents)}</b>
            <div className="order-item-actions flex flex-wrap justify-end gap-2">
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
          ["履约方式", order.pickup ? "到店自提" : order.delivery_company || "待核对"],
          ...(order.receive_time ? [["确认收货时间", dateText(order.receive_time)] as [string, string]] : []),
          ["订单金额", money(order.paid_cents ?? null), "tabular font-semibold"],
        ]} />
      </Card>
      <div className="flex justify-end pb-4">
        <Button variant="secondary" onClick={() => contact({ name: "订单咨询", order: order.order_sn })}>联系订单客服</Button>
      </div>
    </>}
  </MemberFrame>;
}
