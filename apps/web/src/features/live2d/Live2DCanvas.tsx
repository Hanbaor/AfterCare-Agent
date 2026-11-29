import { useEffect, useRef, useState } from "react";
import { init, type L2D } from "l2d";
import { LIVE2D_MODELS, type Live2DModelId, type Live2DMood } from "./live2dBus";

export function Live2DCanvas({
  modelId,
  mood,
  expressionOverride,
  motionSeq,
  speakSeq,
  speakMs = 2600,
  onTapArea,
  onReady,
  className = "",
}: {
  modelId: Live2DModelId;
  mood: Live2DMood;
  expressionOverride?: string;
  motionSeq?: number;
  speakSeq?: number;
  speakMs?: number;
  onTapArea?: (area: string) => void;
  onReady?: (expressions: string[]) => void;
  className?: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const instanceRef = useRef<L2D | null>(null);
  const readyRef = useRef(false);
  const onTapRef = useRef(onTapArea);
  const onReadyRef = useRef(onReady);
  onTapRef.current = onTapArea;
  onReadyRef.current = onReady;

  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const spec = LIVE2D_MODELS[modelId];

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let alive = true;
    readyRef.current = false;
    setStatus("loading");

    let l2d: L2D | null = null;
    try {
      l2d = init(canvas);
      instanceRef.current = l2d;
      l2d.on("tap", (area) => {
        if (alive) onTapRef.current?.(area);
      });
      l2d.on("loaded", () => {
        if (!alive || !l2d) return;
        readyRef.current = true;
        setStatus("ready");
        const exprs = l2d.getExpressions();
        onReadyRef.current?.(exprs);
        const initialExpr = spec.expressions[mood];
        if (initialExpr && exprs.includes(initialExpr)) {
          l2d.setExpression(initialExpr);
        }
      });
      void l2d
        .load({
          path: spec.path,
          scale: spec.scale,
          position: spec.position,
          volume: 0,
          logLevel: "error",
        })
        .catch(() => {
          if (alive) setStatus("error");
        });
    } catch {
      setStatus("error");
    }

    const onResize = () => instanceRef.current?.resize();
    window.addEventListener("resize", onResize);
    return () => {
      alive = false;
      readyRef.current = false;
      window.removeEventListener("resize", onResize);
      try {
        instanceRef.current?.destroy();
      } catch {
        // Ignore teardown race when WebGL context was already released.
      }
      instanceRef.current = null;
    };
  }, [spec.path, spec.scale, spec.position[0], spec.position[1]]);

  // Sync Live2D expression with Agent mood or manual expression override.
  useEffect(() => {
    const l2d = instanceRef.current;
    if (!l2d || !readyRef.current) return;
    const expr = expressionOverride || spec.expressions[mood];
    if (expr) {
      try {
        l2d.setExpression(expr);
      } catch {
        // Model may not define expressions (e.g. Hiyori uses motions).
      }
    }
  }, [mood, expressionOverride, spec.expressions]);

  // Trigger Live2D body motion on demand.
  useEffect(() => {
    const l2d = instanceRef.current;
    if (!l2d || !readyRef.current || !motionSeq) return;
    try {
      l2d.playMotion("TapBody", undefined, 3);
    } catch {
      // Ignore if group absent.
    }
  }, [motionSeq]);

  // Real-time lip-sync driving ParamMouthOpenY while the virtual clerk speaks.
  useEffect(() => {
    const l2d = instanceRef.current;
    if (!l2d || !readyRef.current || !speakSeq) return;
    let raf = 0;
    const start = performance.now();
    const duration = Math.max(800, Math.min(5000, speakMs));

    const tick = (now: number) => {
      const elapsed = now - start;
      if (elapsed >= duration) {
        try {
          l2d.setParams({ ParamMouthOpenY: 0 });
        } catch {}
        return;
      }
      const wave =
        0.35 +
        0.32 * Math.sin(elapsed * 0.024) +
        0.22 * Math.sin(elapsed * 0.053);
      try {
        l2d.setParams({ ParamMouthOpenY: Math.max(0, Math.min(0.95, wave)) });
      } catch {}
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      try {
        instanceRef.current?.setParams({ ParamMouthOpenY: 0 });
      } catch {}
    };
  }, [speakSeq, speakMs]);

  return (
    <div className={`relative select-none ${className}`}>
      <canvas
        ref={canvasRef}
        className="block h-full w-full cursor-pointer"
        aria-label={`${spec.name} Live2D 虚拟客服`}
      />
      {status === "loading" && (
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <span className="rounded-full border border-hairline-soft bg-surface/90 px-3 py-1 text-xs text-ink-muted shadow-card">
            正在唤醒 {spec.name}…
          </span>
        </div>
      )}
      {status === "error" && (
        <div className="absolute inset-0 grid place-items-center p-4 text-center">
          <span className="rounded-xl border border-hairline-soft bg-surface/95 px-3 py-2 text-xs text-ink-muted shadow-card">
            Live2D 渲染需 WebGL 支持
          </span>
        </div>
      )}
    </div>
  );
}
