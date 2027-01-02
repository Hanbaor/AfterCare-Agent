import { useEffect, useRef, useState } from "react";
import { money, type Api, type Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { labelClass, textareaClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState, Notice } from "../../ui/States";
import { serviceIcons, serviceLabels, serviceTips } from "./labels";
import { ProductLine, TicketDetail } from "./TicketDetail";
import { TicketList } from "./TicketList";

export function Support({
  api,
  operator = false,
}: {
  api: Api;
  operator?: boolean;
}) {
  const params = new URLSearchParams(location.search);
  const [selected, select] = useState(params.get("ticket") || "");
  const [category, choose] = useState(params.get("category") || "GENERAL");
  const [items, setItems] = useState<Row[]>([]);
  const [detail, setDetail] = useState<Row | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("IN_PROGRESS");
  const [review, setReview] = useState("PENDING");
  const [filter, setFilter] = useState(params.get("filter_state") || "ALL");
  const [query, setQuery] = useState(params.get("q") || "");
  const [keyword, setKeyword] = useState(query);
  const [serviceFilter, setServiceFilter] = useState(
    params.get("filter_category") || "ALL",
  );
  const [shopFilter, setShopFilter] = useState(params.get("shop") || "");
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [total, setTotal] = useState(0);
  const [cursor, setCursor] = useState<string | null>(null);
  const [moreLoading, setMoreLoading] = useState(false);
  const [listError, setListError] = useState("");
  const listSequence = useRef(0);
  const filters = useRef({
    keyword,
    status: filter,
    category: serviceFilter,
    shop: shopFilter,
  });
  filters.current = {
    keyword,
    status: filter,
    category: serviceFilter,
    shop: shopFilter,
  };
  const [loading, setLoading] = useState(true);
  const [waiting, setWaiting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [product, setProduct] = useState<Row | null>(null);
  const item = params.get("item");
  const [composer, showComposer] = useState(
    !operator && !selected && (params.has("category") || params.has("item")),
  );
  const [loadingOlder, setLoadingOlder] = useState(false);
  async function loadOlder() {
    if (!detail?.messages_before || loadingOlder) return;
    const selectedId = selected;
    const cursor = detail.messages_before;
    setLoadingOlder(true);
    try {
      const page = await api(
        detailPath(selectedId) +
          "/messages?before=" +
          encodeURIComponent(cursor),
      );
      setDetail((current) =>
        current?.ticket_ref === selectedId && current.messages_before === cursor
          ? {
              ...current,
              messages: [
                ...new Map(
                  [...page.items, ...current.messages].map((m: Row) => [
                    m.id,
                    m,
                  ]),
                ).values(),
              ],
              messages_before: page.next_before,
            }
          : current,
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoadingOlder(false);
    }
  }
  const generation = useRef(0);
  const messageKey = useRef(crypto.randomUUID());
  const changeText = (v: string) => {
    setText(v);
    messageKey.current = crypto.randomUUID();
  };
  const listPath = operator ? "ops/ticket-inbox" : "ticket-inbox";
  const detailPath = (id: string) =>
    (operator ? "ops/ticket/" : "tickets/") + id;
  async function refreshList(nextCursor?: string) {
    const sequence = ++listSequence.current;
    const current = filters.current;
    const search = new URLSearchParams({
      keyword: current.keyword,
      status: current.status,
      category: current.category,
      limit: "20",
    });
    if (operator && current.shop) search.set("shop", current.shop);
    if (nextCursor) search.set("cursor", nextCursor);
    nextCursor ? setMoreLoading(true) : setLoading(true);
    setListError("");
    try {
      const result = await api(listPath + "?" + search);
      if (sequence !== listSequence.current) return;
      setItems((previous) =>
        nextCursor
          ? [
              ...new Map(
                [...previous, ...result.items].map((row: Row) => [row.id, row]),
              ).values(),
            ]
          : result.items,
      );
      setCounts(result.counts);
      setTotal(result.total);
      setCursor(result.next_cursor);
    } catch (error) {
      if (sequence === listSequence.current)
        setListError((error as Error).message);
    } finally {
      if (sequence === listSequence.current) {
        setLoading(false);
        setMoreLoading(false);
      }
    }
  }
  async function refreshDetail(id = selected) {
    if (!id) return;
    const sequence = ++generation.current;
    setWaiting(true);
    try {
      const next = await api(detailPath(id));
      if (sequence === generation.current) {
        setDetail(next);
        setStatus(next.status === "OPEN" || next.status === "IN_REVIEW" ? "IN_PROGRESS" : next.status);
        setReview(next.review_decision || "PENDING");
        setNote(next.note || "");
        setError("");
      }
    } catch (e) {
      if (sequence === generation.current) setError(String(e));
    } finally {
      if (sequence === generation.current) setWaiting(false);
    }
  }
  useEffect(() => {
    setItems([]);
    setCounts({});
    setTotal(0);
    setCursor(null);
    void refreshList();
    const current = new URLSearchParams(location.search);
    for (const [key, value] of [
      ["q", keyword],
      ["filter_state", filter === "ALL" ? "" : filter],
      ["filter_category", serviceFilter === "ALL" ? "" : serviceFilter],
      ["shop", operator ? shopFilter : ""],
    ]) {
      value ? current.set(key, value) : current.delete(key);
    }
    history.replaceState(
      null,
      "",
      location.pathname + (current.size ? "?" + current : ""),
    );
    return () => {
      listSequence.current++;
    };
  }, [keyword, filter, serviceFilter, shopFilter, operator]);
  useEffect(() => {
    if (selected) void refreshDetail();
    return () => {
      generation.current++;
    };
  }, [selected]);
  useEffect(() => {
    if (!item || operator) return;
    let active = true;
    api("tools/check_return_eligibility", { order_item_ref: item })
      .then((q) => {
        if (active) setProduct(q);
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [item, operator]);
  function open(id: string) {
    select(id);
    setDetail(null);
    changeText("");
    setNotice("");
    setError("");
    showComposer(false);
    const link = new URLSearchParams(location.search);
    link.set("ticket", id);
    link.delete("category");
    history.replaceState(
      null,
      "",
      (operator ? "/console" : "/support") + "?" + link,
    );
  }
  function newRequest(kind = "GENERAL") {
    generation.current++;
    select("");
    setDetail(null);
    choose(kind);
    changeText("");
    setNotice("");
    setError("");
    showComposer(true);
    history.replaceState(
      null,
      "",
      "/support?category=" +
        kind +
        (item ? "&item=" + encodeURIComponent(item) : ""),
    );
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (composer) {
        const created = await api("tickets", {
          category,
          description: text,
          ...(item ? { order_item_ref: item } : {}),
        });
        await refreshList();
        open(created.ticket_ref);
        setNotice("已登记。客服回复会保存在这条服务记录中。");
      } else if (detail) {
        const next = operator
          ? await api("ops/ticket/" + selected, {
              version: detail.version,
              status,
              note,
              response: text,
              message_id: messageKey.current,
              ...(detail.category === "RETURN_REVIEW"
                ? { review_decision: review }
                : {}),
            })
          : await api("tickets/" + selected + "/messages", {
              message: text,
              message_id: messageKey.current,
            });
        setDetail(next);
        changeText("");
        await refreshList();
        setNotice(operator ? "回复已保存，顾客可以查看。" : "补充说明已送达。");
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const entry =
    "flex items-center gap-3 rounded-lg border border-hairline-soft bg-surface p-4 text-left transition-colors hover:border-ink";
  const entryIcon =
    "grid size-10 shrink-0 place-items-center rounded-full bg-canvas text-ink";
  const entryBody = (title: string, desc: string) => (
    <span className="min-w-0 flex-1">
      <b className="block text-sm font-medium">{title}</b>
      <small className="block text-xs text-ink-muted">{desc}</small>
    </span>
  );
  // On small screens an open record replaces the list, so the list needs to get out of the way.
  const hasPane = !!selected || composer;
  const Wrapper = operator ? "div" : "main";
  return (
    <Wrapper
      className={cx(
        "support-page",
        operator ? "support-operator" : "page-container pt-6 pb-24 md:pt-10 lg:pb-16",
        selected && "support-has-detail",
        composer && "support-compose",
      )}
    >
      {!operator && (
        <>
          <div className="support-breadcrumb mb-3 flex items-center gap-1.5 text-xs text-ink-muted">
            <a className="hover:text-ink" href="/account">
              我的账户
            </a>
            <span>/</span>客户服务
          </div>
          <header className="support-hero mb-6">
            <span className="support-eyebrow text-sm font-medium text-ink-muted">
              CC Shop · 客户服务
            </span>
            <h1 className="mt-1 text-headline md:text-title">我的客服</h1>
            <p className="mt-1.5 text-sm text-ink-muted">
              咨询订单问题，补充商品情况，查看客服回复。
            </p>
          </header>
          <nav className="support-entries mb-6 grid gap-3 md:grid-cols-3" aria-label="服务入口">
            <a className={entry} href="/orders">
              <span className={entryIcon}>
                <Icon name="orders" />
              </span>
              {entryBody("我的订单", "选商品，咨询或申请退货")}
              <Icon name="chevronRight" className="size-4 text-ink-subtle" />
            </a>
            <a className={entry} href="/returns">
              <span className={entryIcon}>
                <Icon name="return" />
              </span>
              {entryBody("退货进度", "查看申请与商家处理状态")}
              <Icon name="chevronRight" className="size-4 text-ink-subtle" />
            </a>
            <button className={entry} onClick={() => newRequest("GENERAL")}>
              <span className={entryIcon}>
                <Icon name="message" />
              </span>
              {entryBody("人工协助", "说明问题，由客服继续跟进")}
              <Icon name="chevronRight" className="size-4 text-ink-subtle" />
            </button>
          </nav>
        </>
      )}
      <div className="support-layout grid grid-cols-1 items-start gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className={cx(hasPane && !operator && "hidden lg:block")}>
          <TicketList
            operator={operator}
            items={items}
            total={total}
            counts={counts}
            cursor={cursor}
            loading={loading}
            moreLoading={moreLoading}
            listError={listError}
            selected={selected}
            query={query}
            keyword={keyword}
            filter={filter}
            serviceFilter={serviceFilter}
            shopFilter={shopFilter}
            onQuery={setQuery}
            onSearch={() => {
              if (keyword === query.trim()) void refreshList();
              else setKeyword(query.trim());
            }}
            onFilter={setFilter}
            onServiceFilter={setServiceFilter}
            onShopFilter={setShopFilter}
            onRefresh={() => void refreshList()}
            onLoadMore={() => void refreshList(cursor!)}
            onOpen={open}
            onClear={() => {
              setQuery("");
              setKeyword("");
              setFilter("ALL");
              setServiceFilter("ALL");
            }}
            onNew={() => newRequest()}
          />
        </div>
        <section
          className={cx(cardClass, "support-content min-w-0 space-y-4 p-5 md:p-6", !hasPane && "hidden lg:block")}
          aria-label={composer ? "发起服务咨询" : "服务详情"}
        >
          {hasPane && !operator && (
            <Button
              variant="ghost"
              size="sm"
              className="quiet support-back -ml-2 lg:hidden"
              onClick={() => {
                generation.current++;
                select("");
                setDetail(null);
                showComposer(false);
                setNotice("");
                history.replaceState(null, "", "/support");
              }}
            >
              ← 全部服务记录
            </Button>
          )}
          {error && (
            <ErrorState
              className="support-error"
              message={error}
              retryLabel="重新读取"
              retry={() =>
                selected ? refreshDetail() : refreshList().catch((e) => setError(String(e)))
              }
            />
          )}
          {notice && (
            <Notice tone="success" className="support-notice">
              {notice}
            </Notice>
          )}
          {composer ? (
            <div className="space-y-4">
              <div className="support-section-title">
                <small className="block text-xs text-ink-muted">选择你需要的帮助</small>
                <h2 className="mt-0.5 text-card">有什么可以帮你？</h2>
              </div>
              <div className="support-types grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4">
                {Object.keys(serviceTips).map((key) => (
                  <button
                    key={key}
                    aria-pressed={category === key}
                    className="flex items-center gap-2 rounded-md border border-hairline px-3 py-2.5 text-sm transition-colors hover:border-ink-subtle aria-pressed:border-ink aria-pressed:bg-canvas aria-pressed:font-medium"
                    onClick={() => choose(key)}
                  >
                    <Icon name={serviceIcons[key]} className="size-4" />
                    {serviceLabels[key]}
                  </button>
                ))}
              </div>
              {product && (
                <ProductLine
                  title={product.title}
                  meta={
                    (product.variant_label || product.sku) +
                    " · 购买 " +
                    product.quantity +
                    " 件 · " +
                    money(product.amount_cents)
                  }
                />
              )}
              <form onSubmit={submit} className="space-y-3">
                <div>
                  <label className={labelClass} htmlFor="service-description">
                    {serviceLabels[category] || "问题描述"}
                  </label>
                  <p className="support-form-tip mt-0.5 mb-2 text-xs text-ink-muted">
                    {serviceTips[category]}
                  </p>
                  <textarea
                    id="service-description"
                    className={textareaClass}
                    maxLength={1500}
                    required
                    value={text}
                    onChange={(e) => changeText(e.target.value)}
                    placeholder="请描述具体问题，方便客服了解情况…"
                    rows={5}
                  />
                </div>
                <div className="support-form-footer flex items-center justify-between gap-3">
                  <small className="tabular text-xs text-ink-subtle">{text.length} / 1500</small>
                  <Button type="submit" disabled={busy || !text.trim()}>
                    {busy ? "正在登记…" : "提交给客服"}
                  </Button>
                </div>
                <p className="support-boundary text-xs text-ink-muted">
                  提交后由人工客服核实并回复。
                </p>
              </form>
            </div>
          ) : waiting && !detail ? (
            <LoadingState>正在读取工单详情…</LoadingState>
          ) : detail ? (
            <TicketDetail
              api={api}
              operator={operator}
              selected={selected}
              detail={detail}
              text={text}
              note={note}
              status={status}
              review={review}
              busy={busy}
              loadingOlder={loadingOlder}
              onText={changeText}
              onNote={setNote}
              onStatus={setStatus}
              onReview={setReview}
              onSubmit={submit}
              onRefresh={() => void refreshDetail()}
              onLoadOlder={() => void loadOlder()}
            />
          ) : (
            <EmptyState
              className="support-empty"
              icon="help"
              title="选择一条服务记录"
              description="在这里核对情况、查看消息并继续处理。"
            />
          )}
        </section>
      </div>
    </Wrapper>
  );
}
