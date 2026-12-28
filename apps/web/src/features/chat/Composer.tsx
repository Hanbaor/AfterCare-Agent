import type { RefObject } from "react";
import type { Enquiry } from "../../lib/types";
import { Button, textLink } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { selectClass } from "../../ui/Field";
import { chipClass } from "./cards";
import { VoiceInputButton } from "./VoiceInputButton";

export function Composer({
  input,
  hidden,
  msg,
  onChange,
  busy,
  recipient,
  drafting,
  reasonCode,
  staffUncertain,
  modelReady,
  mode,
  ctx,
  onSuggest,
  onTrackItem,
  onToggleDraft,
  onReason,
  onBackToAgent,
  onHandoff,
  onSend,
}: {
  input: RefObject<HTMLTextAreaElement | null>;
  hidden: boolean;
  msg: string;
  onChange: (text: string) => void;
  busy: boolean;
  recipient: string | null;
  drafting: boolean;
  reasonCode: string;
  staffUncertain: boolean;
  modelReady: boolean;
  mode?: string;
  ctx?: Enquiry;
  onSuggest: (text: string) => void;
  onTrackItem: () => void;
  onToggleDraft: () => void;
  onReason: (code: string) => void;
  onBackToAgent: () => void;
  onHandoff: () => void;
  onSend: () => void;
}) {
  const suggestions =
    mode === "shopping"
      ? ["预算 5,000 元以内", "哪些支持到店自提试音？", "帮我对比这几款参数"]
      : ctx?.item
        ? ["能退货吗？"]
      : ctx?.order
        ? ["能退货吗？", "查一下售后进度"]
        : ["退货有什么条件？", "帮我查一下订单"];
  return (
    <div className="compose shrink-0 border-t border-hairline-soft bg-surface p-3 md:p-4" hidden={hidden}>
      {!modelReady && !recipient && (
        <p className="hint mb-2 text-xs text-warning">智能客服暂未配置，可转人工处理。</p>
      )}
      {recipient && (
        <div className="composer-recipient mb-2 flex items-center justify-between gap-3 rounded-md bg-canvas px-3 py-2">
          <div className="min-w-0">
            <b className="block text-sm font-medium">给人工客服留言</b>
            <small className="block text-xs text-ink-muted">内容会保存到原服务单，等待客服回复</small>
          </div>
          <Button
            size="sm"
            variant="secondary"
            className="quiet"
            disabled={busy || staffUncertain}
            onClick={onBackToAgent}
          >
            继续问智能助手
          </Button>
        </div>
      )}
      <div className="suggestions scroll-hidden mb-2 flex gap-1.5 overflow-x-auto" hidden={!!recipient}>
        {ctx?.item && (
          <button
            className={cx(chipClass, "aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white")}
            aria-pressed={drafting}
            onClick={onToggleDraft}
          >
            {drafting ? "返回聊天" : "申请整项退货"}
          </button>
        )}
        {ctx?.item && !drafting && (
          <button type="button" className={chipClass} disabled={busy} onClick={onTrackItem}>
            查询这件商品的售后进度
          </button>
        )}
        {!drafting &&
          suggestions.map((t) => (
            <button key={t} className={chipClass} onClick={() => onSuggest(t)}>
              {t}
            </button>
          ))}
      </div>
      {drafting && (
        <div className="draft-field mb-2 flex flex-wrap items-center gap-x-3 gap-y-1">
          <label className="flex items-center gap-2 text-sm font-medium">
            退货原因类型
            <select
              className={cx(selectClass, "h-9! w-44! font-normal")}
              value={reasonCode}
              onChange={(e) => onReason(e.target.value)}
            >
              <option value="QUALITY">商品质量问题</option>
              <option value="WRONG_ITEM">收到的商品不符</option>
              <option value="UNWANTED">不再需要</option>
              <option value="OTHER">其他原因</option>
            </select>
          </label>
          <small className="text-xs text-ink-muted">确认方案后才会提交申请。</small>
        </div>
      )}
      <div className="rounded-lg border border-hairline transition-colors focus-within:border-ink">
        <textarea
          ref={input}
          value={msg}
          rows={2}
          className="block max-h-40 min-h-16 w-full resize-none rounded-t-lg bg-transparent px-3.5 py-3 text-sm leading-relaxed placeholder:text-ink-subtle focus:outline-none"
          maxLength={recipient ? 1500 : drafting ? 200 : 1250}
          readOnly={!!recipient && (busy || staffUncertain)}
          aria-label={recipient ? "给人工客服留言" : drafting ? "原因说明" : "咨询内容"}
          placeholder={
            recipient
              ? "补充问题、使用情况或你希望的处理方式…"
              : drafting
                ? "请描述商品问题或退货原因"
                : "输入你想问的问题…"
          }
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <div className="send-row flex items-center gap-3 px-2 pb-2">
          {!recipient && (
            <Button size="sm" variant="ghost" className="plain" disabled={busy} onClick={onHandoff}>
              转人工
            </Button>
          )}
          <a
            href={
              recipient
                ? "/support?ticket=" + encodeURIComponent(recipient)
                : "/support" + (ctx?.item ? "?item=" + encodeURIComponent(ctx.item) : "")
            }
            className={cx(textLink, "chat-service-link font-normal text-ink-muted")}
          >
            服务记录
          </a>
          <div className="ml-auto flex items-center gap-2">
            <VoiceInputButton
              disabled={busy || (!!recipient && staffUncertain)}
              onTranscript={(text) => onChange(msg.trim() ? `${msg.trim()} ${text}` : text)}
            />
            <Button
              size="sm"
              disabled={
              busy ||
              !msg.trim() ||
              (!recipient && !drafting && !modelReady) ||
              (drafting && msg.trim().length > 200)
            }
            onClick={onSend}
          >
            {recipient
              ? staffUncertain
                ? "重试原留言"
                : "发送给人工"
              : drafting
                ? "生成退货方案"
                : "发送"}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
