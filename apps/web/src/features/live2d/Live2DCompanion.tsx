import { useEffect, useState } from "react";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { Live2DCanvas } from "./Live2DCanvas";
import { SilverMaidCanvas } from "./SilverMaidCanvas";
import { MAID_ACTIONS } from "./maidSkeleton";
import {
  LIVE2D_MODELS,
  MOOD_META,
  onLive2D,
  type Live2DModelId,
  type Live2DMood,
} from "./live2dBus";

const MODEL_KEY = "aftercare:live2d:model:v2";
const COLLAPSED_KEY = "aftercare:live2d:collapsed";
const MODEL_ORDER: Live2DModelId[] = ["maid", "haru", "hiyori"];

export function Live2DCompanion({
  onContact,
  hiddenOnSmall,
  path,
  chatOpen = false,
}: {
  onContact: () => void;
  hiddenOnSmall: boolean;
  path: string;
  chatOpen?: boolean;
}) {
  const [modelId, setModelId] = useState<Live2DModelId>(() => {
    const saved = localStorage.getItem(MODEL_KEY);
    return saved === "haru" || saved === "hiyori" ? saved : "maid";
  });
  const [collapsed, setCollapsed] = useState<boolean>(
    () => localStorage.getItem(COLLAPSED_KEY) === "1",
  );
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [viewMode, setViewMode] = useState<"full" | "half">("full");
  const [actionIdx, setActionIdx] = useState(0);
  const [showBones, setShowBones] = useState(false);
  const [mood, setMood] = useState<Live2DMood>("idle");
  const [badgeOverride, setBadgeOverride] = useState<string | undefined>();
  const [text, setText] = useState(MOOD_META.idle.defaultText);
  const [bubbleOpen, setBubbleOpen] = useState(true);
  const [expressions, setExpressions] = useState<string[]>([]);
  const [exprIndex, setExprIndex] = useState(-1);
  const [motionSeq, setMotionSeq] = useState(0);
  const [speakSeq, setSpeakSeq] = useState(0);
  const [speakMs, setSpeakMs] = useState(2600);

  function speakAloud(line: string, force = false) {
    if ((!voiceEnabled && !force) || typeof window === "undefined" || !("speechSynthesis" in window)) {
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(line.replace(/[~～…]/g, ""));
      utter.lang = "zh-CN";
      utter.rate = modelId === "maid" ? 1.0 : 1.05;
      utter.pitch = modelId === "hiyori" ? 1.18 : modelId === "maid" ? 0.96 : 1.06;
      const zhVoice = window.speechSynthesis
        .getVoices()
        .find((v) => v.lang.toLowerCase().startsWith("zh"));
      if (zhVoice) utter.voice = zhVoice;
      window.speechSynthesis.speak(utter);
    } catch {
      // Ignore browser speech restrictions.
    }
  }

  // React to global Agent / Policy / Recovery Lab events.
  useEffect(() => {
    return onLive2D((payload) => {
      const nextMood = payload.mood ?? "idle";
      const nextText = payload.text || MOOD_META[nextMood].defaultText;
      setMood(nextMood);
      setBadgeOverride(payload.badge);
      setExprIndex(-1);
      setText(nextText);
      setBubbleOpen(true);
      setSpeakMs(payload.speakMs ?? 2400);
      setSpeakSeq((n) => n + 1);
      speakAloud(nextText);
      if (payload.motion || nextMood === "done" || nextMood === "alert") {
        setMotionSeq((n) => n + 1);
      }
    });
  }, [voiceEnabled, modelId]);

  // Context-aware greeting when navigating between pages.
  useEffect(() => {
    setBadgeOverride(undefined);
    if (path === "/policy") {
      setMood("rag");
      setText("来到政策混合检索实验室了。输入任何售后问题，我替你核对词法命中与 BGE 向量融合得分。");
      setSpeakSeq((n) => n + 1);
    } else if (path === "/console") {
      setMood("idle");
      setText("这里是操作员控制台。点「故障演练」，让我现场验证回执丢失与防篡改防线。");
    } else if (path.startsWith("/confirm/")) {
      setMood("confirm");
      setText(MOOD_META.confirm.defaultText);
      setSpeakSeq((n) => n + 1);
    } else if (path === "/orders") {
      setMood("idle");
      setText("选一件已签收的商品，我可以帮你核验退货资格并拟好双确认草案。");
    }
  }, [path]);

  function toggleVoice() {
    const next = !voiceEnabled;
    setVoiceEnabled(next);
    if (next) {
      const line =
        modelId === "maid"
          ? "语音播报已开启。……别嫌我声音太冷淡，售后条款我会一字不落念给你听。"
          : "语音播报已开启！以后每次核验和回复我都会念给你听哦～";
      setText(line);
      setBadgeOverride("语音已开");
      setBubbleOpen(true);
      setSpeakSeq((n) => n + 1);
      speakAloud(line, true);
    } else if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      setBadgeOverride("已静音");
    }
  }

  function toggleModel() {
    const idx = MODEL_ORDER.indexOf(modelId);
    const next = MODEL_ORDER[(idx + 1) % MODEL_ORDER.length];
    setModelId(next);
    setExprIndex(-1);
    localStorage.setItem(MODEL_KEY, next);
    setMood("done");
    setBadgeOverride("换班上线");
    const line =
      next === "maid"
        ? "专属白银女仆已回到岗位。动动鼠标试试我的银瞳跟随与高马尾物理摆动吧。"
        : next === "hiyori"
          ? "锵锵！元气助理 Hiyori 换班上线啦～点我可以随时召唤智能客服哦！"
          : "首席售后顾问 Haru 回到岗位啦，8 种表情差分已就绪～";
    setText(line);
    setBubbleOpen(true);
    setSpeakSeq((n) => n + 1);
    speakAloud(line);
  }

  function cycleExpression() {
    if (expressions.length > 0) {
      const next = (exprIndex + 1) % expressions.length;
      setExprIndex(next);
      setBadgeOverride("表情 " + expressions[next]);
      const line =
        modelId === "maid"
          ? `已切换「${expressions[next]}」。……满意了吗？没事的话就去看看订单吧。`
          : `已切换 Live2D 表情 ${expressions[next]}，动动鼠标看看我的眼神跟随吧～`;
      setText(line);
      setBubbleOpen(true);
      setSpeakSeq((n) => n + 1);
      speakAloud(line);
    } else {
      setMotionSeq((n) => n + 1);
      setBadgeOverride("互动动作");
      const line = "给你演示一个互动动作！随时点下方按钮打开在线客服～";
      setText(line);
      setBubbleOpen(true);
      setSpeakSeq((n) => n + 1);
      speakAloud(line);
    }
  }

  function toggleCollapse(next: boolean) {
    setCollapsed(next);
    localStorage.setItem(COLLAPSED_KEY, next ? "1" : "0");
  }

  function handleTap(area: string) {
    setExprIndex(-1);
    setBadgeOverride("触碰互动");
    let line: string;
    if (modelId === "maid") {
      if (area === "Head") {
        setMood("shy");
        line = "……别、别突然摸我的头，发带会歪掉的！虽然你的订单我已经盯好了……";
      } else {
        setMood("alert");
        line = "哈啊……请专心核对售后方案，不要乱戳女仆的围裙。有事点下方「找小拾聊天」。";
      }
    } else if (area === "Head") {
      setMood("shy");
      line = "哎呀～别戳头啦，发型会乱掉的！要查订单还是退货直接告诉我嘛～";
    } else {
      setMood("done");
      line = "我在听哦！点下面的「找小拾聊天」，我就能帮你核对订单与售后政策～";
    }
    setText(line);
    setBubbleOpen(true);
    setMotionSeq((n) => n + 1);
    setSpeakSeq((n) => n + 1);
    speakAloud(line);
  }

  const spec = LIVE2D_MODELS[modelId];
  const meta = MOOD_META[mood];
  const exprOverride = exprIndex >= 0 ? expressions[exprIndex] : undefined;

  return (
    <>
      {/* Mobile compact floating trigger (keeps small viewports uncluttered) */}
      <button
        onClick={onContact}
        className={cx(
          "floating-help fixed right-4 bottom-20 z-30 h-12 items-center gap-2 rounded-full bg-agent pr-5 pl-3 text-sm font-medium text-white shadow-overlay transition-transform duration-200 hover:-translate-y-0.5 md:hidden",
          hiddenOnSmall ? "hidden" : "flex",
        )}
      >
        <span className="grid size-6 place-items-center rounded-full bg-white/20 text-xs font-bold">
          拾
        </span>
        客服
      </button>

      {/* Desktop Live2D Virtual Agent Stage */}
      <aside
        aria-label="Live2D 虚拟客服看板娘"
        className={cx(
          "fixed bottom-5 z-50 hidden flex-col items-end transition-all duration-300 md:flex",
          chatOpen ? "right-[30rem] max-xl:hidden" : "right-5",
        )}
      >
        {collapsed ? (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => toggleCollapse(false)}
              className="flex h-11 items-center gap-2 rounded-full border border-hairline bg-surface/95 px-4 text-xs font-medium text-ink shadow-overlay backdrop-blur-md transition-all hover:-translate-y-0.5 hover:border-agent"
            >
              <span className="size-2 rounded-full bg-agent" />
              唤醒 {spec.name}
            </button>
            <button
              type="button"
              onClick={onContact}
              className="floating-help flex h-11 items-center gap-2 rounded-full bg-agent px-4 text-sm font-medium text-white shadow-overlay transition-transform hover:-translate-y-0.5"
            >
              <Icon name="chat" className="size-4" />
              客服
            </button>
          </div>
        ) : (
          <div className="flex w-[274px] flex-col items-end">
            {/* Frosted MomoTalk-style Dialogue Bubble */}
            {bubbleOpen && (
              <div className="animate-rise relative mb-1 w-full rounded-2xl border border-hairline bg-surface/95 p-3.5 shadow-overlay backdrop-blur-md">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="rounded-xs bg-agent px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-white">
                      {spec.name}
                    </span>
                    <span className={cx("rounded-full px-2 py-0.5 text-[10px] font-semibold", meta.tone)}>
                      {badgeOverride || meta.badge}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setBubbleOpen(false)}
                    aria-label="收起对话气泡"
                    className="grid size-5 place-items-center rounded-full text-ink-subtle transition-colors hover:bg-surface-2 hover:text-ink"
                  >
                    <Icon name="close" className="size-3" />
                  </button>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-ink">{text}</p>
                <span
                  aria-hidden="true"
                  className="absolute -bottom-1.5 right-16 size-3 rotate-45 border-r border-b border-hairline bg-surface"
                />
              </div>
            )}

            {/* Real WebGL Virtual Agent Stage */}
            <div
              className={cx(
                "relative transition-all duration-300",
                spec.engine === "webgl-rig" && viewMode === "full"
                  ? "h-[388px] w-[274px]"
                  : "h-[300px] w-[262px]",
              )}
            >
              {spec.engine === "webgl-rig" ? (
                <SilverMaidCanvas
                  mood={mood}
                  expressionOverride={exprOverride}
                  action={MAID_ACTIONS[actionIdx].id}
                  viewMode={viewMode}
                  showBones={showBones}
                  motionSeq={motionSeq}
                  speakSeq={speakSeq}
                  speakMs={speakMs}
                  onTap={handleTap}
                  onReady={(exprs) => setExpressions(exprs)}
                />
              ) : (
                <Live2DCanvas
                  modelId={modelId}
                  mood={mood}
                  expressionOverride={exprOverride}
                  motionSeq={motionSeq}
                  speakSeq={speakSeq}
                  speakMs={speakMs}
                  onTapArea={handleTap}
                  onReady={(exprs) => setExpressions(exprs)}
                  className="h-full w-full"
                />
              )}
            </div>

            {/* Secondary Rig Controls for 22-Bone Full-Body SilverMaid */}
            {spec.engine === "webgl-rig" && (
              <div className="-mt-1 mb-1.5 flex w-full items-center justify-end gap-1.5">
                <button
                  type="button"
                  onClick={() => setViewMode((m) => (m === "full" ? "half" : "full"))}
                  className="rounded-full border border-hairline bg-surface/95 px-2.5 py-1 text-[11px] font-medium whitespace-nowrap text-ink shadow-xs backdrop-blur-md transition-colors hover:border-agent hover:text-agent-ink"
                >
                  {viewMode === "full" ? "切半身" : "看全身"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const next = (actionIdx + 1) % MAID_ACTIONS.length;
                    setActionIdx(next);
                    const act = MAID_ACTIONS[next];
                    setBadgeOverride("动作 · " + act.label);
                    if (act.id === "wave") {
                      setMood("done");
                      setExprIndex(-1);
                    } else if (act.id === "bow") {
                      setMood("confirm");
                      setExprIndex(-1);
                    } else if (act.id === "focus") {
                      setMood("rag");
                      setExprIndex(-1);
                    } else {
                      setMood("idle");
                      setExprIndex(-1);
                    }
                    setMotionSeq((n) => n + 1);
                  }}
                  className="rounded-full border border-hairline bg-surface/95 px-2.5 py-1 text-[11px] font-medium whitespace-nowrap text-ink shadow-xs backdrop-blur-md transition-colors hover:border-agent hover:text-agent-ink"
                >
                  动作：{MAID_ACTIONS[actionIdx].label}
                </button>
                <button
                  type="button"
                  onClick={() => setShowBones((b) => !b)}
                  aria-pressed={showBones}
                  title="显示/隐藏 22 根实时关节骨骼"
                  className={cx(
                    "rounded-full border px-2.5 py-1 text-[11px] font-medium whitespace-nowrap shadow-xs backdrop-blur-md transition-colors",
                    showBones
                      ? "border-agent bg-agent text-white"
                      : "border-hairline bg-surface/95 text-ink-muted hover:border-agent hover:text-ink",
                  )}
                >
                  22 骨骼
                </button>
              </div>
            )}

            {/* Sleek Glass Control Dock */}
            <div
              className={cx(
                "flex w-full items-center justify-between gap-1 rounded-2xl border border-hairline bg-surface/95 p-1.5 shadow-overlay backdrop-blur-md",
                spec.engine !== "webgl-rig" && "-mt-3",
              )}
            >
              <button
                type="button"
                onClick={onContact}
                className="floating-help flex h-9 flex-1 items-center justify-center gap-1.5 rounded-xl bg-agent px-3 text-xs font-semibold whitespace-nowrap text-white transition-colors hover:bg-agent-ink"
              >
                <Icon name="chat" className="size-3.5 shrink-0" />
                找小拾聊天
              </button>
              <button
                type="button"
                onClick={cycleExpression}
                title="切换 Live2D 表情/动作"
                className="grid h-9 shrink-0 px-2 place-items-center rounded-xl text-[11px] font-medium whitespace-nowrap text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink"
              >
                表情
              </button>
              <button
                type="button"
                onClick={toggleModel}
                title={`切换模型（当前：${spec.name}）`}
                className="grid h-9 shrink-0 px-2 place-items-center rounded-xl text-[11px] font-medium whitespace-nowrap text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink"
              >
                换人
              </button>
              <button
                type="button"
                onClick={toggleVoice}
                title={voiceEnabled ? "关闭语音播报" : "开启中文语音播报"}
                aria-pressed={voiceEnabled}
                className={cx(
                  "grid h-9 shrink-0 px-2 place-items-center rounded-xl text-[11px] font-medium whitespace-nowrap transition-colors",
                  voiceEnabled
                    ? "bg-agent-soft text-agent-ink"
                    : "text-ink-muted hover:bg-surface-2 hover:text-ink",
                )}
              >
                {voiceEnabled ? "语音开" : "静音"}
              </button>
              <button
                type="button"
                onClick={() => toggleCollapse(true)}
                title="最小化 Live2D 看板娘"
                aria-label="最小化 Live2D 看板娘"
                className="grid size-9 shrink-0 place-items-center rounded-xl text-ink-subtle transition-colors hover:bg-surface-2 hover:text-ink"
              >
                <Icon name="close" className="size-3.5" />
              </button>
            </div>
          </div>
        )}
      </aside>
    </>
  );
}
