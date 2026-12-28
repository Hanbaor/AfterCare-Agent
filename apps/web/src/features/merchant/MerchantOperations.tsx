import { useEffect, useRef, useState, type FormEvent } from "react";
import { dateText, money, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { ErrorState, LoadingState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { Pagination } from "../../ui/Tabs";
import { orderState, pickupState, type OrderInfo } from "../store/orderInfo";
import { ShippingTimeline, type TrackingInfo } from "../store/ShippingTimeline";
import { MerchantProductImages } from "./MerchantProductImages";

type InventoryItem = {
  id: number;
  name: string;
  brand_name?: string;
  product_category_name?: string;
  description?: string;
  sku_code: string;
  variant: string;
  price_cents: number | null;
  publish_status: number;
  stock: number;
  lock_stock: number;
};

type Order = {
  order_ref: string;
  order_sn: string;
  status: number;
  create_time: string;
  quantity: number;
  preparing: number;
  delivery_company?: string;
  delivery_sn?: string;
};

function InventoryRow({ item, save, addVariant, editImages, editProduct }: {
  item: InventoryItem;
  save: (item: InventoryItem, stock: number, published: boolean, price: number) => Promise<void>;
  addVariant?: () => void;
  editImages?: () => void;
  editProduct?: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const form = `inventory-${item.sku_code}`;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setPending(true);
    setMessage("");
    setError(false);
    try {
      await save(item, Number(fields.get("stock")), fields.has("published"), Math.round(Number(fields.get("price")) * 100));
      setMessage("已保存");
    } catch (err) {
      setError(true);
      setMessage((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  return <tr>
    <th scope="row">
      {item.name}<small className="merchant-sku">{item.variant}</small>
      <small className="merchant-sku">{item.sku_code}</small>
      {(editProduct || addVariant || editImages) && <div className="mt-1 flex flex-wrap gap-2">
        {editProduct && <button type="button" className="merchant-add-variant" onClick={editProduct}>编辑信息</button>}
        {addVariant && <button type="button" className="merchant-add-variant" onClick={addVariant}>新增规格</button>}
        {editImages && <button type="button" className="merchant-add-variant" onClick={editImages}>管理图片</button>}
      </div>}
    </th>
    <td><input aria-label={`${item.sku_code} 售价（元）`} className={inputClass}
      key={item.price_cents} form={form} type="number" name="price" min="0.01" max={100000} step="0.01"
      defaultValue={item.price_cents == null ? "" : (item.price_cents / 100).toFixed(2)} required disabled={pending} /></td>
    <td>{item.lock_stock}</td>
    <td><input aria-label={`${item.sku_code} 总库存`} className={inputClass}
      key={item.stock} form={form} type="number" name="stock" min={item.lock_stock} max={100000}
      defaultValue={item.stock} required disabled={pending} /></td>
    <td><label><input key={item.publish_status} form={form} name="published" type="checkbox"
      defaultChecked={Boolean(item.publish_status)} disabled={pending} /> 上架</label></td>
    <td>
      <form id={form} onSubmit={(event) => void submit(event)}>
        <Button type="submit" variant="secondary" size="sm" disabled={pending}>保存</Button>
      </form>
      {message && <small role={error ? "alert" : "status"} className="merchant-sku">{message}</small>}
    </td>
  </tr>;
}

function useMerchantRows<T>(api: Api, path: string) {
  const [rows, setRows] = useState<T[]>();
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const [more, setMore] = useState(false);
  const currentRequest = useRef(0);

  async function reload() {
    const request = ++currentRequest.current;
    try {
      const result = await api(path + "?page=" + page);
      if (request !== currentRequest.current) return;
      setRows(result.items);
      setMore(result.has_more);
      setError("");
    } catch (err) {
      if (request === currentRequest.current) setError((err as Error).message);
      throw err;
    }
  }

  function load() {
    void reload().catch(() => {});
  }

  useEffect(load, [api, path, page]);
  const pagination = (page > 1 || more) && <Pagination className="mt-3" summary={`第 ${page} 页`}
    canPrev={page > 1} canNext={more} onPrev={() => setPage(page - 1)} onNext={() => setPage(page + 1)} />;
  return { rows, error, reload, load, pagination, showFirst: async () => {
    if (page === 1) await reload();
    else setPage(1);
  } };
}

function NewProduct({ api, reload }: { api: Api; reload: () => Promise<void> }) {
  const [request, setRequest] = useState(() => crypto.randomUUID());
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [desc, setDesc] = useState("");
  const [aiBusy, setAiBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setPending(true);
    setStatus("");
    setError("");
    try {
      await api("merchant/products", {
        request_id: request,
        name: values.get("name"),
        brand: values.get("brand"),
        category: values.get("category"),
        variant: values.get("variant"),
        price_cents: Math.round(Number(values.get("price")) * 100),
        stock: Number(values.get("stock")),
      });
      form.reset();
      setDesc("");
      setRequest(crypto.randomUUID());
      setStatus("商品已建档，可在列表中上架。");
      await reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  return <details className="merchant-new-product">
    <summary>新建商品</summary>
    <form onSubmit={(event) => void submit(event)}>
      <fieldset className="merchant-product-fields" disabled={pending}>
        <Field label="商品名称"><input className={inputClass} name="name" required minLength={2} maxLength={100} /></Field>
        <Field label="品牌"><input className={inputClass} name="brand" required maxLength={64} /></Field>
        <Field label="器乐分类"><select className={selectClass} name="category">
          <option>吉他与贝斯</option>
          <option>键盘与合成器</option>
          <option>管弦与打击乐</option>
          <option>音频与效果器</option>
          <option>琴弦与配件</option>
        </select></Field>
        <Field label="首发规格 / 配置"><input className={inputClass} name="variant" required maxLength={64} placeholder="例如：原木亮光 · 含原装琴箱" /></Field>
        <Field label="售价（元）"><input className={inputClass} name="price" required type="number" min={0.01} max={100000} step={0.01} /></Field>
        <Field label="初始库存"><input className={inputClass} name="stock" required type="number" min={0} max={100000} /></Field>
      </fieldset>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-medium text-ink">商品简介与卖点（可选，最多 240 字）</span>
          <Button type="button" size="sm" variant="secondary" disabled={aiBusy || pending} onClick={async (ev) => {
            const formEl = ev.currentTarget.closest("form");
            if (!formEl) return;
            const fd = new FormData(formEl);
            const name = String(fd.get("name") || "").trim();
            const brand = String(fd.get("brand") || "").trim();
            if (name.length < 2 || !brand) { setError("请先填写商品名称和品牌，再点击 AI 生成卖点文案"); return; }
            setAiBusy(true); setError("");
            try {
              const res = await api("merchant/copilot/draft-copy", {
                name, brand, category: String(fd.get("category") || "吉他与贝斯"),
                variant: String(fd.get("variant") || "标准配置").trim() || "标准配置",
              });
              setDesc(res.description || "");
            } catch (e) { setError((e as Error).message); }
            finally { setAiBusy(false); }
          }}>{aiBusy ? "AI 撰写中…" : "✨ AI 生成专业卖点"}</Button>
        </div>
        <textarea className={inputClass + " min-h-16 py-2"} name="description" maxLength={240} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="介绍面板木材、音色特点、附赠配件或出货调校服务" disabled={pending} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <label className="inline-flex items-center gap-1.5 text-sm">
          <input type="checkbox" name="published" defaultChecked disabled={pending} /> 创建后立即上架开售
        </label>
        <Button type="submit" size="sm" disabled={pending}>{pending ? "正在保存…" : "保存商品"}</Button>
      </div>
      {status && <p role="status" className="merchant-notice">{status}</p>}
      {error && <p role="alert" className="merchant-error">{error}</p>}
    </form>
  </details>;
}

export function MerchantInventory({ api }: { api: Api }) {
  const { rows, error, reload, load, pagination, showFirst } = useMerchantRows<InventoryItem>(api, "merchant/catalog");
  const [selected, setSelected] = useState<{ kind: "variant" | "images" | "edit"; item: InventoryItem }>();

  async function save(item: InventoryItem, stock: number, published: boolean, price: number) {
    await api("merchant/catalog", {
      id: item.id, sku: item.sku_code, stock, published,
      expected_stock: item.stock, expected_published: Boolean(item.publish_status),
      ...(price !== item.price_cents ? { price_cents: price, expected_price_cents: item.price_cents } : {}),
    });
    await reload();
  }

  return <section className="merchant-panel">
    <h1>商品与库存</h1>
    <p>售价和库存按规格维护。商品上下架对所有规格生效。</p>
    <NewProduct api={api} reload={showFirst} />
    {selected?.kind === "variant" && <NewVariant key={selected.item.id} api={api} item={selected.item}
      reload={reload} close={() => setSelected(undefined)} />}
    {selected?.kind === "images" && <MerchantProductImages key={selected.item.id} api={api}
      product={selected.item} close={() => setSelected(undefined)} />}
    {selected?.kind === "edit" && <EditProduct key={selected.item.id} api={api}
      item={selected.item} reload={reload} close={() => setSelected(undefined)} />}
    <Button variant="secondary" size="sm" onClick={load}>刷新库存</Button>
    {error ? <ErrorState message={error} retry={load} /> : !rows ? <LoadingState>正在查询商品</LoadingState> :
      rows.length ? <div className="merchant-table-wrap"><table className="merchant-table merchant-stock">
        <thead><tr><th>商品 / 规格</th><th>售价（元）</th><th>锁定库存</th><th>总库存</th><th>商品状态</th><th>操作</th></tr></thead>
        <tbody>{rows.map((item, index) => {
          const firstVariant = rows[index - 1]?.id !== item.id;
          return <InventoryRow key={item.sku_code} item={item} save={save}
            editProduct={firstVariant ? () => setSelected({ kind: "edit", item }) : undefined}
            addVariant={firstVariant ? () => setSelected({ kind: "variant", item }) : undefined}
            editImages={firstVariant ? () => setSelected({ kind: "images", item }) : undefined} />;
        })}</tbody>
      </table></div> : <p>暂无商品。</p>}
    {pagination}
  </section>;
}

function NewVariant({ api, item, reload, close }: {
  api: Api; item: InventoryItem; reload: () => Promise<void>; close: () => void;
}) {
  const [request, setRequest] = useState(() => crypto.randomUUID());
  const [pending, setPending] = useState(false);
  const [feedback, setFeedback] = useState<{ message: string; success: boolean }>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setPending(true);
    setFeedback(undefined);
    try {
      await api(`merchant/products/${item.id}/variants`, {
        request_id: request, variant: fields.get("variant"),
        price_cents: Math.round(Number(fields.get("price")) * 100), stock: Number(fields.get("stock")),
      });
      setRequest(crypto.randomUUID());
      form.reset();
      setFeedback({ message: "规格已添加。", success: true });
      await reload();
    } catch (err) {
      setFeedback({ message: (err as Error).message, success: false });
    } finally {
      setPending(false);
    }
  }

  return <section className="merchant-order-detail">
    <div className="flex items-start justify-between gap-2">
      <div><h2>新增规格</h2><small className="text-ink-muted">{item.name}</small></div>
      <Button variant="ghost" size="sm" onClick={close} disabled={pending}>关闭</Button>
    </div>
    <form onSubmit={(event) => void submit(event)}>
      <fieldset className="merchant-product-fields" disabled={pending}>
        <Field label="新规格名称"><input className={inputClass} name="variant" required maxLength={64} autoFocus /></Field>
        <Field label="新规格售价（元）"><input className={inputClass} name="price" type="number" required min="0.01" max={100000} step="0.01" /></Field>
        <Field label="新规格库存"><input className={inputClass} name="stock" type="number" required min={0} max={100000} /></Field>
      </fieldset>
      <Button size="sm" type="submit" disabled={pending}>保存新规格</Button>
      {feedback && <p role={feedback.success ? "status" : "alert"} className={feedback.success ? "merchant-notice" : "merchant-error"}>
        {feedback.message}
      </p>}
    </form>
  </section>;
}

export function MerchantOrders({ api }: { api: Api }) {
  const { rows, error, load, pagination } = useMerchantRows<Order>(api, "merchant/orders");
  const [selected, setSelected] = useState("");
  return <section className="merchant-panel">
    <div className="flex items-center justify-between gap-2">
      <h1>商城订单</h1>
      <Button variant="secondary" size="sm" onClick={load}>刷新订单</Button>
    </div>
    {selected && <MerchantOrderDetails key={selected} api={api} refId={selected} onClose={() => setSelected("")} updated={load} />}
    {error ? <ErrorState message={error} retry={load} /> : !rows ? <LoadingState>正在查询订单</LoadingState> :
      rows.length ? <div className="merchant-table-wrap"><table className="merchant-table">
        <thead><tr><th>订单编号</th><th>配送方式 / 运单</th><th>状态</th><th>数量</th><th>下单时间</th><th>操作</th></tr></thead>
        <tbody>{rows.map((order) => {
          const isShipping = Boolean(order.delivery_company) && order.delivery_company !== "到店自提";
          const status = order.status === 2 && order.order_sn.startsWith("SW")
            ? (isShipping ? (order.preparing ? "待发货" : "已发货 · 配送中") : pickupState(order.status, !order.preparing))
            : orderState[order.status] || "待核对";
          return <tr key={order.order_ref}>
            <th scope="row">{order.order_sn}</th>
            <td className="text-xs">
              <div>{order.delivery_company || "到店自提"}</div>
              {order.delivery_sn && <div className="tabular text-ink-muted">{order.delivery_sn}</div>}
            </td>
            <td><StatusTag tone={toneForStatus(status)}>{status}</StatusTag></td>
            <td>{order.quantity}</td>
            <td>{dateText(order.create_time)}</td>
            <td><Button variant="ghost" size="sm" onClick={() => setSelected(order.order_ref)} aria-pressed={selected === order.order_ref}>查看明细</Button></td>
          </tr>;
        })}</tbody>
      </table></div> : <p>暂无本店订单。</p>}
    {pagination}
  </section>;
}

function MerchantOrderDetails({ api, refId, onClose, updated }: {
  api: Api; refId: string; onClose: () => void; updated: () => void;
}) {
  const [order, setOrder] = useState<OrderInfo>();
  const [tracking, setTracking] = useState<TrackingInfo>();
  const [trackingBusy, setTrackingBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const retry = useRef<{ operation_id: string; buyer_note: string; carrier: string; tracking_no: string } | undefined>(undefined);
  const path = "merchant/orders/" + refId;

  async function load() {
    const data = await api(path);
    setOrder(data);
    setError("");
    if (data?.fulfillment_mode === "shipping") {
      api("shipping/orders/" + refId + "/tracking").then(setTracking).catch(() => {});
    }
  }

  async function pushTracking(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fd = new FormData(event.currentTarget);
    setTrackingBusy(true);
    setError("");
    try {
      const next = await api("shipping/merchant/orders/" + refId + "/tracking", {
        stage: String(fd.get("stage") || "IN_TRANSIT"),
        location: String(fd.get("location") || "").trim(),
        description: String(fd.get("description") || "").trim(),
      });
      setTracking(next);
      setNotice("物流节点已更新，买家端实时可见。");
      event.currentTarget.reset();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setTrackingBusy(false);
    }
  }

  useEffect(() => { void load().catch((err) => setError(err.message)); }, [refId]);

  async function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fd = new FormData(event.currentTarget);
    const note = String(fd.get("buyer_note") || "").trim();
    const carrier = String(fd.get("carrier") || "").trim();
    const tracking_no = String(fd.get("tracking_no") || "").trim();
    const request = retry.current && retry.current.buyer_note === note && retry.current.carrier === carrier && retry.current.tracking_no === tracking_no
      ? retry.current
      : { operation_id: crypto.randomUUID(), buyer_note: note, carrier, tracking_no };
    retry.current = request;
    setBusy(true);
    setError("");
    try {
      await api(path + "/ready", request);
      setNotice("备货已登记，买家可在订单详情查看。");
      await load();
      updated();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="merchant-order-detail">
    <div className="flex items-start justify-between gap-2">
      <div>
        <h2>本店订单明细</h2>
        {order && <small className="tabular break-all text-ink-muted">{order.order_sn}</small>}
      </div>
      <Button size="sm" variant="ghost" onClick={onClose}>关闭明细</Button>
    </div>
    {error && <ErrorState message={error} retry={() => void load().catch((err) => setError(err.message))} />}
    {notice && <p className="merchant-notice" role="status">{notice}</p>}
    {!order ? !error && <LoadingState>正在读取订单明细…</LoadingState> : <>
      <div className="merchant-table-wrap">
        <table className="merchant-table">
          <thead><tr><th>商品</th><th>规格</th><th>数量</th><th>商品小计</th></tr></thead>
          <tbody>{order.sections.flatMap((section) => section.items.map((line) =>
            <tr key={line.order_item_ref}>
              <th scope="row">{line.title}</th><td>{line.variant_label}</td><td>{line.quantity}</td><td>{money(line.amount_cents)}</td>
            </tr>,
          ))}</tbody>
        </table>
      </div>
      {order.sections.map((section) => section.ready_at && <p key={section.store_id ?? "platform"}>
        备货时间 {dateText(section.ready_at)} {section.buyer_note}
      </p>)}
      {order.fulfillment_mode === "shipping" && (
        <div className="mt-3 rounded-lg border border-hairline bg-surface p-3 text-xs space-y-1">
          <b className="text-ink">买家防震专递收件信息</b>
          <p className="text-ink-muted">收件人：{order.receiver_name || "—"} · {order.receiver_phone || "—"}</p>
          <p className="text-ink-muted">收货地址：{order.receiver_detail_address || "—"}</p>
          {order.buyer_order_note && <p className="text-ink-muted">买家调校备注：{order.buyer_order_note}</p>}
          {order.delivery_sn && <p className="font-medium text-ink">已登记运单：{order.delivery_company} · {order.delivery_sn}</p>}
        </div>
      )}
      {order.fulfillment_mode === "shipping" && tracking && (
        <div className="mt-3 rounded-lg border border-hairline bg-surface p-3.5 space-y-3">
          <h3 className="text-sm font-semibold text-ink">物流轨迹</h3>
          <ShippingTimeline tracking={tracking} />
          {order.raw_status === 2 && order.delivery_sn && (
            <form onSubmit={(e) => void pushTracking(e)} className="grid gap-2 border-t border-hairline-soft pt-3 md:grid-cols-[152px_140px_minmax(0,1fr)_auto]">
              <select className={selectClass} name="stage" defaultValue="IN_TRANSIT">
                <option value="IN_TRANSIT">干线运输中</option>
                <option value="OUT_FOR_DELIVERY">同城派送中</option>
                <option value="PACKED">质检复核</option>
              </select>
              <input className={inputClass} name="location" maxLength={60} placeholder="城市 / 网点" />
              <input className={inputClass} name="description" required maxLength={200} placeholder="物流动态描述，如：已到达北京朝阳分拨中心" />
              <Button size="sm" type="submit" disabled={trackingBusy}>
                {trackingBusy ? "提交中…" : "更新轨迹"}
              </Button>
            </form>
          )}
        </div>
      )}
      {order.can_prepare && <form className="mt-3 space-y-2.5" onSubmit={(event) => void prepare(event)}>
        {order.fulfillment_mode === "shipping" && (
          <div className="grid gap-2.5 sm:grid-cols-2">
            <Field label="快递承运商">
              <select className={selectClass} name="carrier" defaultValue="顺丰速运（防震专递）">
                <option value="顺丰速运（防震专递）">顺丰速运（防震专递）</option>
                <option value="德邦大件乐器专递">德邦大件乐器专递</option>
                <option value="京东物流（保价防震）">京东物流（保价防震）</option>
              </select>
            </Field>
            <Field label="快递运单号">
              <input className={inputClass} name="tracking_no" required maxLength={64} placeholder="例如：SF16889203412" />
            </Field>
          </div>
        )}
        <Field label={order.fulfillment_mode === "shipping" ? "出货调校与防震打包说明" : "出货调校与门店提货说明"}>
          <textarea className={inputClass + " min-h-16 py-2"} name="buyer_note" maxLength={300}
            placeholder={order.fulfillment_mode === "shipping" ? "例如：已松半音防震打包，附赠湿度包与调校检验卡" : "可填写弦距/调音检查结果、门店地址与试音提货时段"} />
        </Field>
        <Button className="mt-1" type="submit" size="sm" disabled={busy}>
          {busy ? "正在登记…" : order.fulfillment_mode === "shipping" ? "登记调校并确认发货" : "登记调校完成并备货"}
        </Button>
      </form>}
    </>}
  </section>;
}


function EditProduct({ api, item, reload, close }: {
  api: Api; item: InventoryItem; reload: () => Promise<void>; close: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [feedback, setFeedback] = useState<{ message: string; success: boolean }>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setPending(true);
    setFeedback(undefined);
    try {
      await api(`merchant/products/${item.id}`, {
        name: String(fields.get("name") || "").trim(),
        brand: String(fields.get("brand") || "").trim(),
        category: String(fields.get("category") || "吉他与贝斯"),
        description: String(fields.get("description") || "").trim(),
      });
      setFeedback({ message: "商品信息已更新。", success: true });
      await reload();
    } catch (err) {
      setFeedback({ message: (err as Error).message, success: false });
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="merchant-order-detail">
      <div className="flex items-start justify-between gap-2">
        <div><h2>编辑商品资料</h2><small className="text-ink-muted">商品 #{item.id}</small></div>
        <Button variant="ghost" size="sm" onClick={close} disabled={pending}>关闭</Button>
      </div>
      <form className="mt-3 space-y-3" onSubmit={(event) => void submit(event)}>
        <fieldset className="merchant-product-fields" disabled={pending}>
          <Field label="商品名称"><input className={inputClass} name="name" required minLength={2} maxLength={100} defaultValue={item.name} /></Field>
          <Field label="品牌"><input className={inputClass} name="brand" required maxLength={64} defaultValue={item.brand_name || "CC Shop"} /></Field>
          <Field label="器乐分类"><select className={selectClass} name="category" defaultValue={item.product_category_name || "吉他与贝斯"}>
            <option>吉他与贝斯</option>
            <option>键盘与合成器</option>
            <option>管弦与打击乐</option>
            <option>音频与效果器</option>
            <option>琴弦与配件</option>
          </select></Field>
        </fieldset>
        <Field label="商品简介与卖点">
          <textarea className={inputClass + " min-h-16 py-2"} name="description" maxLength={240} defaultValue={item.description || ""} disabled={pending} />
        </Field>
        <Button type="submit" size="sm" disabled={pending}>{pending ? "正在保存…" : "保存修改"}</Button>
        {feedback && <p role={feedback.success ? "status" : "alert"} className={feedback.success ? "merchant-notice" : "merchant-error"}>{feedback.message}</p>}
      </form>
    </section>
  );
}
