import { useEffect, useRef, useState } from "react";
import { Attachments } from "./Attachments";
import type { Api, Row } from "./retail-types";

const labels: Record<string,string> = {OPEN:"等待客服受理",IN_PROGRESS:"客服处理中",RESOLVED:"处理已结束"};
export function ChatServiceCase({ api, ticket }: { api: Api; ticket: string }) {
  const [detail,D]=useState<Row|null>(null),[open,O]=useState(false),[text,T]=useState(""),
    [busy,B]=useState(false),[error,E]=useState(""),[notice,N]=useState("");
  const pending=useRef<{message:string;message_id:string}|null>(null);
  async function refresh() {
    try { D(await api("tickets/"+ticket)); E(""); } catch(e) { E((e as Error).message); }
  }
  useEffect(()=>{ void refresh(); },[ticket]);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if(busy || (!pending.current && !text.trim())) return;
    const intent=pending.current || {message:text.trim(),message_id:crypto.randomUUID()};
    pending.current=intent; B(true);E("");N("");
    try {
      D(await api("tickets/"+ticket+"/messages",intent));
      pending.current=null;T("");N("补充已发送，客服可以在原服务单查看。");
    } catch(e) { E((e as Error).message+"。可刷新核对，或重试这条补充。"); }
    finally { B(false); }
  }
  return <div className="assistance-card chat-service-case">
    <small>人工服务记录</small>
    <h3>{detail ? labels[detail.status] || "等待核对" : "服务诉求已登记"}</h3>
    {detail && <p>{detail.subject}</p>}
    {(detail?.latest_operator_message ? [detail.latest_operator_message] : []).map((m: Row)=>
      <blockquote key={m.id}><b>客服最新回复</b><p>{m.body}</p></blockquote>)}
    <div className="assistance-actions">
      <button className="care-outline" onClick={()=>{ O(!open); if(!open) void refresh(); }}>{open ? "收起补充" : "补充说明 / 图片"}</button>
      <a href={"/support?ticket="+encodeURIComponent(ticket)}>完整服务记录 →</a>
    </div>
    {open && detail && <>
      <div className="case-recent-messages">
        {detail.messages.slice(-3).map((m: Row)=><p key={m.id}><small>{m.role==="operator"?"客服":"我"}：</small>{m.body}</p>)}
      </div>
      <form onSubmit={submit}>
        <label>补充给客服<textarea aria-label="补充给客服" value={text} maxLength={1500} readOnly={busy || !!pending.current}
          placeholder="继续说明问题或期望的处理方式" onChange={e=>T(e.target.value)} /></label>
        <button disabled={busy || (!text.trim() && !pending.current)}>{busy ? "正在发送…" : pending.current ? "重试原补充" : "发送补充"}</button>
      </form>
      <Attachments api={api} ticket={ticket} rows={detail.attachments || []} operator={false} onChanged={refresh} />
    </>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
    <button className="quiet" onClick={()=>void refresh()}>刷新服务进度</button>
  </div>;
}

