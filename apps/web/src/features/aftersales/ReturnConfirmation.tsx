import { reasons } from "./shared";
import { useEffect, useRef, useState } from "react";
import { dateText, money, type Api, type Row } from "../../lib/types";
import { Button, LinkButton } from "../../ui/Button";
import { Card, DetailList } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { ErrorState, LoadingState } from "../../ui/States";
import { Stepper } from "../../ui/Stepper";
import { ReceiptTicket } from "./ReceiptTicket";
import { RETURN_STEPS } from "./ReturnRequest";
import { ItemSummary, MemberFrame, phase, PolicySources, StatusBanner } from "./shared";

/** What exactly this approval is bound to: the core trust property of the page. */
function BindingCard({ a, waiting }: { a: Row; waiting: boolean }) {
  const rows: [string, string, string?][] = [
    ["方案版本", "v" + a.version, "tabular font-medium"],
    ["方案核验码", String(a.hash || "").slice(0, 12), "font-mono text-xs"],
    ["条款版本", String(a.proposal.rule_version ?? "—")],
  ];
  if (waiting) rows.push(["确认有效期", dateText(a.expires) + " 前", "tabular"]);
  return (
    <Card className="lg:sticky lg:top-24">
      <h2 className="flex items-center gap-2 text-base">
        <Icon name="shield" className="size-4" />
        这次确认绑定的内容
      </h2>
      <p className="mt-1.5 text-sm text-ink-muted">
        你的批准只对下面这一版方案有效。内容发生变化或超过有效期后，这次批准不能再用于提交。
      </p>
      <DetailList className="mt-4 border-t border-hairline-soft pt-3" rows={rows} />
      <ul className="mt-4 space-y-2 border-t border-hairline-soft pt-4 text-xs text-ink-muted">
        {[
          "核对无误后由本人点击确认才会正式登记售后申请",
          "提交时商城会重新核对资格、数量和金额",
          "重复点击只会产生一笔申请",
        ].map((text) => (
          <li key={text} className="flex items-start gap-2">
            <Icon name="check" className="mt-px size-3.5 text-ink" strokeWidth={2.2} />
            {text}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function ReturnConfirmation({
  api,
  refId,
}: {
  api: Api;
  refId: string;
}) {
  const [a, setA] = useState<Row>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [receipt, setReceipt] = useState<Row>();
  const [resume, setResume] = useState(0);
  const committing = useRef(false),
    live = useRef(true);
  const chat = new URLSearchParams(location.search).get("chat");
  async function read() {
    try {
      const next = await api("confirm/" + refId);
      if (live.current) setA(next);
    } catch (e) {
      if (live.current) setError(String(e));
    }
  }
  useEffect(() => {
    live.current = true;
    void read();
    return () => {
      live.current = false;
    };
  }, [refId]);
  useEffect(() => {
    if (!a) return;
    if (a.state === "APPROVED" && !committing.current) {
      committing.current = true;
      setBusy(true);
      api("tools/commit_return_application", { action_ref: refId })
        .then((v) => {
          if (live.current) {
            setA(v);
            setError("");
          }
        })
        .catch((e) => {
          if (live.current) {
            setError(
              "提交回执暂时未取得，请查询原申请状态，避免重新申请。" +
                String(e),
            );
            void read();
          }
        })
        .finally(() => {
          if (live.current) setBusy(false);
        });
    }
    if (["APPROVED", "SUBMITTING", "UNKNOWN"].includes(a.state)) {
      const id = setInterval(() => void read(), 2500);
      return () => clearInterval(id);
    }
    if (a.state === "SUCCEEDED" && a.application) {
      api("tools/get_after_sales_application", {
        application_ref: a.application,
      })
        .then((v) => {
          if (live.current) setReceipt(v);
        })
        .catch(() => {});
    }
  }, [a?.state, a?.application, refId, resume]);
  async function decide(approve: boolean) {
    if (!a || busy) return;
    setBusy(true);
    setError("");
    try {
      const next = await api("confirm/" + refId, {
        version: a.version,
        hash: a.hash,
        approve,
      });
      if (live.current) setA(next);
    } catch (e) {
      setError(String(e));
      await read();
    } finally {
      if (live.current) setBusy(false);
    }
  }
  const done = a?.state === "SUCCEEDED";
  const waiting = a?.state === "WAITING_APPROVAL";
  const permissionChanged = a?.state === "REJECTED" && a.last_error?.code === "MERCHANT_PERMISSION_DENIED";
  const tone = done
    ? ("success" as const)
    : waiting
      ? ("agent" as const)
      : ["UNKNOWN", "SUBMITTING", "APPROVED", "NEEDS_REVIEW"].includes(a?.state ?? "")
        ? ("warning" as const)
        : ("neutral" as const);
  return (
    <MemberFrame
      title={done ? "售后申请已登记" : "核对售后申请"}
      current="returns"
      back="/returns"
    >
      {!done && (
        <Card className="py-4 md:py-4">
          <Stepper steps={RETURN_STEPS} current={1} />
        </Card>
      )}
      {error && <ErrorState message={error} retry={read} className="care-error" />}
      {!a ? (
        !error && <LoadingState className="care-loading">正在读取本人申请…</LoadingState>
      ) : (
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0 space-y-4">
            <StatusBanner
              tone={tone}
              icon={done ? "check" : waiting ? "lock" : "return"}
              title={done ? receipt?.status || "申请已登记" : permissionChanged ? "店铺授权已变更" : phase[a.state]}
              className={cx(done && "care-submitted")}
            >
              <p>
                {done
                  ? "已收到商城申请编号，无需重复提交。接下来等待商家处理；申请登记不代表退款到账。"
                  : waiting
                    ? "请核对商品、数量、申请原因和参考金额。确认后将向商家提交申请。"
                    : ["UNKNOWN", "SUBMITTING"].includes(a.state)
                      ? "正在核对原行动的结果，请勿重新申请。"
                      : a.state === "REJECTED"
                        ? permissionChanged
                          ? "这次委托办理已停止。买家可以自行核对并提交这件商品的售后申请。"
                          : "本次没有提交新的申请。请重新核对商品与规则，再生成并确认方案。"
                        : "请查看当前状态；失效或被替代的申请无法继续提交。"}
              </p>
              {a.last_error && (
                <p role="status" className="mt-1">
                  {a.last_error.message}
                </p>
              )}
            </StatusBanner>
            <Card className="care-form-panel">
              <h2 className="mb-4 text-card">申请商品</h2>
              <ItemSummary p={{ ...a.proposal, amount_cents: undefined }} />
              <DetailList
                className="care-details mt-5 border-t border-hairline-soft pt-4"
                rows={[
                  ["售后类型", "整项退货申请"],
                  [
                    "申请原因",
                    [reasons[a.proposal.reason_code], a.proposal.reason]
                      .filter((v, idx, arr) => Boolean(v) && arr.indexOf(v) === idx)
                      .join(" · "),
                  ],
                  ...(done
                    ? []
                    : ([
                        [
                          "参考申请金额",
                          money(a.proposal.amount_cents),
                          "care-price tabular text-lead font-semibold",
                        ],
                      ] as [string, string, string][])),
                  ["申请数量", a.proposal.quantity + " 件（该商品项的全部购买数量）"],
                  ...(a.application && !done
                    ? ([["申请编号", a.application, "tabular font-medium"]] as [string, string, string][])
                    : []),
                ]}
              />
            </Card>
            {waiting && (
              <div className="care-confirm-actions flex flex-wrap items-center justify-end gap-2 [overflow-x:clip] py-1">
                <Button
                  variant="secondary"
                  size="lg"
                  className="care-outline"
                  disabled={busy}
                  onClick={() => decide(false)}
                >
                  撤销草稿
                </Button>
                <Button
                  size="lg"
                  className="care-primary font-medium"
                  disabled={busy}
                  onClick={() => decide(true)}
                >
                  {busy ? "正在保存确认…" : "确认并提交申请"}
                </Button>
              </div>
            )}
            {!waiting && (
              <div className="care-detail-actions flex flex-wrap justify-end gap-2">
                <Button variant="secondary" className="care-outline" onClick={read}>
                  重新读取状态
                </Button>
                {a.state === "APPROVED" && !busy && (
                  <Button
                    className="care-primary"
                    onClick={() => {
                      committing.current = false;
                      setResume((n) => n + 1);
                    }}
                  >
                    继续登记已确认申请
                  </Button>
                )}
                {done && (
                  <LinkButton
                    className="care-primary"
                    href={"/returns?application=" + encodeURIComponent(a.application)}
                  >
                    查看售后详情
                  </LinkButton>
                )}
                {chat && (
                  <LinkButton
                    variant="secondary"
                    className="care-outline"
                    href={"/orders?chat=" + encodeURIComponent(chat)}
                  >
                    返回客服对话
                  </LinkButton>
                )}
                {permissionChanged ? (
                  <LinkButton className="care-primary"
                    href={"/returns?apply=" + encodeURIComponent(a.proposal.order_item_ref)}>
                    前往买家售后
                  </LinkButton>
                ) : ["EXPIRED", "SUPERSEDED", "CANCELLED", "REJECTED"].includes(a.state) && (
                  <LinkButton variant="secondary" className="care-outline" href="/orders">
                    返回订单重新选择
                  </LinkButton>
                )}
              </div>
            )}
            <PolicySources
              summary="查看适用规则与申请版本"
              sources={a.proposal.sources || []}
              lead={
                <p>
                  申请版本 {a.version} · 规则 {a.proposal.rule_version}
                </p>
              }
            />
          </div>
          {done && a.application ? (
            <ReceiptTicket a={a} status={receipt?.status} />
          ) : (
            <BindingCard a={a} waiting={waiting} />
          )}
        </div>
      )}
    </MemberFrame>
  );
}
