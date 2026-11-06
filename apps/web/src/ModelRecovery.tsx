import { useEffect, useState } from "react";
import { type Api, type Row } from "./retail-types";

export function ModelRecovery({
  api,
  failure,
  onChoose,
  item,
}: {
  api: Api;
  failure: Row;
  onChoose: () => void;
  item?: string;
}) {
  const [state, setState] = useState<Row>(),
    [now, setNow] = useState(Date.now()),
    [error, setError] = useState("");
  async function check() {
    setError("");
    try {
      setState(await api("model-status"));
    } catch {
      setError("暂时无法检查，请刷新页面重试。");
    }
  }
  useEffect(() => {
    let active = true;
    api("model-status")
      .then((r) => {
        if (active) setState(r);
      })
      .catch(() => {
        if (active) setError("暂时无法检查，请刷新页面重试。");
      });
    return () => {
      active = false;
    };
  }, []);
  const until =
    state?.retry_at ||
    (failure.code === "MODEL_QUEUE_BUSY" ? failure.retry_at : null);
  const seconds = until
    ? Math.max(0, Math.ceil((Date.parse(until) - now) / 1000))
    : 0;
  useEffect(() => {
    if (!until) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [until]);
  return (
    <div className="model-recovery" role="status">
      <strong>
        {failure.code === "MODEL_QUEUE_BUSY"
          ? "智能回复正在排队"
          : "智能回复暂时未完成"}
      </strong>
      <p>
        {state?.state === "BUDGET_EXHAUSTED"
          ? "当前智能回复额度已用完，自助售后与人工服务仍可使用。"
          : seconds > 0
            ? "最早 " +
              seconds +
              " 秒后可再试智能回复；现在也可以继续自助办理。"
            : state
              ? "可重新发送问题尝试智能回复，或直接选择订单办理。"
              : "正在检查当前服务状态…"}
      </p>
      {error && <p>{error}</p>}
      <div>
        {item ? (
          <a href={"/returns?apply=" + encodeURIComponent(item)}>
            填写退货申请
          </a>
        ) : (
          <button onClick={onChoose}>选择订单继续</button>
        )}
        <a href="/returns">查看售后记录</a>
        <button className="plain" onClick={() => void check()}>
          检查服务状态
        </button>
      </div>
    </div>
  );
}
