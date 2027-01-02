import { useEffect, useState } from "react";
import { money, type Api, type Contact, type Me, type Row } from "../../lib/types";
import { Button, LinkButton } from "../../ui/Button";
import { Card, SectionHeading } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { labelClass, Requirement, selectClass, textareaClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { QuickVisionInspect } from "../support/VisionInspectCard";
import { ErrorState, LoadingState } from "../../ui/States";
import { Stepper } from "../../ui/Stepper";
import { ItemSummary, MemberFrame, PolicySources, reasons } from "./shared";

export const RETURN_STEPS = ["填写申请", "核对并确认", "查看处理进度"];

export function ReturnRequest({
  api,
  me,
  item,
  contact,
}: {
  api: Api;
  me: Me;
  item: string;
  contact: Contact;
}) {
  const [q, setQ] = useState<Row>(),
    [sources, setSources] = useState<Row[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [service, setService] = useState("return"),
    [code, setCode] = useState(""),
    [reason, setReason] = useState(""),
    [review, setReview] = useState<Row>();
  const slot = "care-form:" + me.owner + ":" + me.shop + ":" + item;
  useEffect(() => {
    let active = true;
    Promise.all([
      api("tools/check_return_eligibility", { order_item_ref: item }),
      api("tools/search_after_sales_policy", {
        query: "退货申请 原因 整项数量 确认",
        order_item_ref: item,
      }),
    ])
      .then(([quote, policies]) => {
        if (active) {
          setQ(quote);
          setSources(policies);
          try {
            const saved = JSON.parse(sessionStorage.getItem(slot) || "null");
            if (saved) {
              setCode(saved.code || "");
              setReason(saved.reason || "");
              if (["return", "repair", "exchange"].includes(saved.service))
                setService(saved.service);
            }
          } catch {}
        }
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [item, slot]);
  useEffect(() => {
    if (q)
      sessionStorage.setItem(slot, JSON.stringify({ code, reason, service }));
  }, [q, code, reason, service, slot]);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy || !q) return;
    setBusy(true);
    setError("");
    try {
      if (service !== "return") {
        const t = await api("tickets", {
          category: service === "repair" ? "REPAIR" : "EXCHANGE",
          description: reason,
          order_item_ref: item,
        });
        sessionStorage.removeItem(slot);
        location.assign("/support?ticket=" + encodeURIComponent(t.ticket_ref));
      } else {
        const proposal = await api("tools/prepare_return_application", {
          order_item_ref: item,
          reason_code: code,
          reason: reason.trim() || reasons[code],
        });
        if (proposal.state === "HUMAN_REVIEW") {
          setReview(proposal);
        } else if (proposal.action_ref) {
          sessionStorage.removeItem(slot);
          location.assign("/confirm/" + proposal.action_ref);
        }
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const decision: Record<string, string> = {
    NOT_RECEIVED: "当前订单尚不满足已收货条件，暂时无法申请退货。",
    OUTSIDE_WINDOW: "当前商品已超出本商店配置的申请期限，可联系人工核实。",
    ALREADY_EXISTS: "该商品已有售后申请，请直接查看原申请进度。",
    LEGACY_REVIEW: "订单有需要人工核对的历史售后记录。",
  };
  return (
    <MemberFrame title="申请售后" current="returns" back="/orders">
      <Card className="py-4 md:py-4">
        <Stepper steps={RETURN_STEPS} current={0} />
      </Card>
      {error && <ErrorState message={error} className="care-error" />}
      {!q ? (
        !error && <LoadingState className="care-loading">正在核对订单商品…</LoadingState>
      ) : (
        <>
          <Card className="care-form-panel">
            <SectionHeading
              title="申请商品"
              action={<span className="text-xs text-ink-muted">CC Shop</span>}
              className="care-section-heading mb-4"
            />
            <ItemSummary p={q} />
          </Card>
          {review ? (
            <Card className="care-form-panel care-review flex flex-col items-center py-10 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-warning-soft text-warning">
                <Icon name="help" />
              </span>
              <h2 className="mt-3 text-card">需要人工核实</h2>
              <p className="mt-1 max-w-md text-sm text-ink-muted">{review.message}</p>
              <LinkButton
                className="care-primary mt-5"
                href={"/support?ticket=" + review.ticket_ref}
              >
                补充说明 / 查看回复
              </LinkButton>
            </Card>
          ) : (
            <Card className="care-form-panel">
              <form onSubmit={submit} className="space-y-5">
                <h2 className="text-card">售后信息</h2>
                <div>
                  <p className={cx(labelClass, "mb-2")}>服务类型</p>
                  <div className="care-type-options grid gap-2 sm:grid-cols-3">
                    {[
                      ["return", "退货申请", "退回该商品项的全部数量"],
                      ["exchange", "换货咨询", "由客服核实换货条件"],
                      ["repair", "维修咨询", "由客服核实检测安排"],
                    ].map(([v, l, desc]) => (
                      <button
                        type="button"
                        key={v}
                        aria-pressed={service === v}
                        className="relative rounded-md border border-hairline p-3 text-left transition-colors hover:border-ink-subtle aria-pressed:border-ink aria-pressed:bg-canvas"
                        onClick={() => {
                          setService(v);
                          setError("");
                        }}
                      >
                        <Icon name={v === "repair" ? "repair" : "return"} className="size-4" />
                        <b className="mt-2 block text-sm font-medium">{l}</b>
                        <small className="mt-0.5 block text-xs text-ink-muted">{desc}</small>
                        {service === v && (
                          <i className="absolute top-2.5 right-2.5 grid size-5 place-items-center rounded-full bg-ink text-white not-italic">
                            <Icon name="check" className="size-3" strokeWidth={2.4} />
                          </i>
                        )}
                      </button>
                    ))}
                  </div>
                </div>
                {service === "return" && !q.eligible ? (
                  <div className="care-review rounded-md bg-warning-soft p-4 text-sm">
                    <p className="text-warning">
                      {decision[q.decision] || "当前条件暂不支持自动申请，可联系人工核实。"}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <LinkButton size="sm" variant="secondary" className="care-outline" href="/returns">
                        查看已有售后
                      </LinkButton>
                      <Button
                        size="sm"
                        variant="secondary"
                        className="care-outline"
                        onClick={() => contact({ name: q.title, sku: q.sku, item })}
                      >
                        联系客服
                      </Button>
                    </div>
                  </div>
                ) : (
                  <>
                    {service === "return" && (
                      <div>
                        <label className={cx(labelClass, "mb-1.5")} htmlFor="return-reason">
                          申请原因 <Requirement required />
                        </label>
                        <select
                          id="return-reason"
                          className={selectClass}
                          required
                          value={code}
                          onChange={(e) => setCode(e.target.value)}
                        >
                          <option value="">请选择申请原因</option>
                          {Object.entries(reasons).map(([v, l]) => (
                            <option key={v} value={v}>
                              {l}
                            </option>
                          ))}
                        </select>
                        <div className="care-amount-row mt-4 flex items-baseline justify-between rounded-md bg-canvas px-4 py-3">
                          <span className="text-sm text-ink-muted">整项参考申请金额</span>
                          <strong className="tabular text-lead font-semibold">
                            {money(q.amount_cents)}
                          </strong>
                        </div>
                        <p className="care-field-help mt-1.5 text-xs text-ink-muted">
                          共 {q.quantity} 件，金额由商城按实际支付数据核算，最终处理需等待商家审核。
                        </p>
                        {(code === "QUALITY" || code === "WRONG_ITEM") && (
                          <div className="mt-4">
                            <QuickVisionInspect api={api} />
                          </div>
                        )}
                      </div>
                    )}
                    <div>
                      <label className={cx(labelClass, "mb-1.5")} htmlFor="return-description">
                        {service === "return" ? "补充说明" : "问题描述"}{" "}
                        <Requirement required={service !== "return" || code !== "UNWANTED"} />
                      </label>
                      <textarea
                        id="return-description"
                        className={textareaClass}
                        rows={4}
                        maxLength={200}
                        required={service !== "return" || code !== "UNWANTED"}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder={
                          service === "return"
                            ? "请如实描述商品问题、收货情况或退货原因"
                            : "请描述商品问题和你希望得到的帮助"
                        }
                      />
                      <small className="care-counter tabular mt-1 block text-right text-xs text-ink-subtle">
                        {reason.length}/200
                      </small>
                    </div>
                    <div className="care-submit-bar flex flex-wrap items-center justify-between gap-3 border-t border-hairline-soft pt-4">
                      <span className="text-xs text-ink-muted">
                        {service === "return"
                          ? "下一步会展示完整申请，核对后再提交。"
                          : "提交后由客服跟进，不会直接换货出库或产生维修费用。"}
                      </span>
                      <Button
                        type="submit"
                        className="care-primary"
                        disabled={busy || (service === "return" && !code)}
                      >
                        {busy
                          ? "正在保存…"
                          : service === "return"
                            ? "下一步，核对申请"
                            : "提交咨询"}
                      </Button>
                    </div>
                  </>
                )}
              </form>
            </Card>
          )}
          {sources.length > 0 && (
            <PolicySources summary="申请须知与适用条款" sources={sources} />
          )}
        </>
      )}
    </MemberFrame>
  );
}
