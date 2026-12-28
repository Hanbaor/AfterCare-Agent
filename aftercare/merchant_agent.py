"""Merchant-side Operations Copilot Agent (runs inside worker role with isolated LLM credentials)."""

import asyncio
import json
import os
import re

import httpx as _default_httpx

from .agent_llm import ModelContextLimit, ModelRateLimited, provider_delay
from .config import required
from .db import db as _default_db


def _compact_store_ctx(store_ctx: dict) -> dict:
    """Trim verbose catalog/order arrays to top 12 entries (80% prompt token reduction)."""
    out = {}
    for k, v in store_ctx.items():
        if isinstance(v, list) and len(v) > 12:
            out[k] = v[:12]
            out[f"{k}_truncated_from"] = len(v)
        else:
            out[k] = v
    return out


def _copilot_fallback_reply(store_ctx: dict, ops_live_block: str = "") -> str:
    """Grounded real-time operational summary when upstream LLM is temporarily rate-limited."""
    store_name = store_ctx.get("store_name") or "本店"
    ov = store_ctx.get("overview") or {}
    low = store_ctx.get("low_stock_skus") or store_ctx.get("low_stock_items") or []
    pending_orders = ov.get("pending_orders", 0)
    pending_returns = ov.get("pending_returns", 0)
    published = ov.get("published_count", 0)
    total_prods = ov.get("product_count", 0)
    low_cnt = ov.get("low_stock_skus", len(low) if isinstance(low, list) else 0)
    lines = [
        f"### {store_name} · 实时经营简报",
        f"- **在售商品**：{published} / {total_prods} 款在售，低库存预警 SKU **{low_cnt}** 个",
        f"- **待处理订单**：**{pending_orders}** 笔待调校备货/发运",
        f"- **待审售后退货**：**{pending_returns}** 笔待审核或收货确认",
        "",
        "**优先处理建议**：",
    ]
    step = 1
    if pending_returns:
        lines.append(f"{step}. 前往「售后审核」核验退回乐器状态与序列号，及时完成审批或收货确认。")
        step += 1
    if pending_orders:
        lines.append(f"{step}. 前往「订单与备货」完成出库前弦距/音准检查并录入顺丰或备货状态。")
        step += 1
    if low_cnt:
        lines.append(f"{step}. 前往「乐器与库存」为低库存热销型号补足库存，避免缺货流失。")
        step += 1
    if step == 1:
        lines.append("1. 当前门店库存、订单与售后均处于健康状态，可结合旺季上新或优化商品实拍图。")
    lines.append("")
    if ops_live_block.strip():
        lines.append("")
        lines.append(ops_live_block.strip())
    lines.append("")
    lines.append("> 注：外部大模型服务当前处于短暂限流冷却，以上数据均直接读取自本店实时数据库，稍后可继续追问深度分析。")
    return "\n".join(lines)


def _llm_config():
    return (
        required("LLM_BASE_URL").rstrip("/"),
        required("LLM_API_KEY"),
        required("LLM_MODEL"),
        os.getenv("LLM_ENABLE_THINKING", "false").lower() == "true",
    )


async def _chat_complete(
    messages,
    *,
    task="merchant-copilot",
    max_tokens=900,
    temperature=0.35,
    model_override=None,
    is_vision=False,
    db_fn=None,
    http_client=None,
):
    db = db_fn or _default_db
    httpx = http_client or _default_httpx
    base, api_key, default_model, thinking = _llm_config()
    model = model_override or default_model
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if not thinking and not is_vision:
        payload["enable_thinking"] = False
    if is_vision:
        reserve = 1800 + max_tokens
    else:
        reserve = len(json.dumps(payload, ensure_ascii=False).encode()) + max_tokens
        if reserve > 65000:
            raise ModelContextLimit("当前商家助手上下文超过单次请求限制")
    interval = max(0, min(30, float(os.getenv("MODEL_MIN_INTERVAL", "0"))))
    wait_seconds = 0.0
    with db() as c:
        c.execute(
            "INSERT INTO model_budget(campaign) VALUES('project-v1') ON CONFLICT DO NOTHING"
        )
        if interval:
            reservation = c.execute(
                "SELECT next_call_at,greatest(0,extract(epoch FROM next_call_at-now())) delay FROM model_budget WHERE campaign='project-v1' FOR UPDATE"
            ).fetchone()
            wait_seconds = float(reservation["delay"])
            if wait_seconds > 35:
                raise ModelRateLimited(
                    "本地调用队列繁忙，请稍后再试",
                    source="local_queue",
                    retry_at=reservation["next_call_at"],
                )
            c.execute(
                "UPDATE model_budget SET next_call_at=greatest(now(),next_call_at)+%s*interval '1 second' WHERE campaign='project-v1'",
                (interval,),
            )
        if not c.execute(
            "UPDATE model_budget SET attempts=attempts+1,tokens=tokens+%s WHERE campaign='project-v1' AND attempts<%s AND tokens+%s<=%s AND (retry_at IS NULL OR retry_at<=now()) RETURNING attempts",
            (
                reserve,
                int(os.getenv("MODEL_ATTEMPTS", "1000")),
                reserve,
                int(os.getenv("MODEL_TOKENS", "2000000")),
            ),
        ).fetchone():
            limited = c.execute(
                "SELECT retry_at,retry_at>now() limited FROM model_budget WHERE campaign='project-v1'"
            ).fetchone()
            if limited and limited["limited"]:
                raise ModelRateLimited(
                    "模型服务处于冷却期，请稍后再试",
                    source="provider_cooldown",
                    retry_at=limited["retry_at"],
                )
            raise ValueError("本项目模型调用预算已用尽")
        attempt = c.execute(
            "INSERT INTO usage_attempt(task,model,tokens) VALUES(%s,%s,%s) RETURNING id",
            (task, model, reserve),
        ).fetchone()["id"]
    if wait_seconds:
        await asyncio.sleep(wait_seconds)
    async with httpx.AsyncClient(timeout=45) as client:
        try:
            resp = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
        except httpx.HTTPError as exc:
            with db() as c:
                c.execute(
                    "UPDATE usage_attempt SET outcome=%s WHERE id=%s",
                    (
                        "TIMEOUT"
                        if isinstance(exc, httpx.TimeoutException)
                        else "TRANSPORT_ERROR",
                        attempt,
                    ),
                )
            raise
        if resp.status_code == 429:
            delay = provider_delay(resp.headers.get("Retry-After"))
            metric = re.search(
                r"\b(RPM|RPH|RPD|TPM|TPD|IPM|IPD)\b", resp.text[:4096], re.IGNORECASE
            )
            limit_type = metric.group(1).upper() if metric else None
            with db() as c:
                until = c.execute(
                    "UPDATE model_budget SET retry_at=greatest(retry_at,now()+%s*interval '1 second') WHERE campaign='project-v1' RETURNING retry_at",
                    (delay,),
                ).fetchone()["retry_at"]
                c.execute(
                    "UPDATE usage_attempt SET outcome='RATE_LIMITED',http_status=429,limit_type=%s WHERE id=%s",
                    (limit_type, attempt),
                )
            raise ModelRateLimited(
                "模型服务拒绝调用，请稍后再试", retry_at=until, limit_type=limit_type
            )
        if not resp.is_success:
            with db() as c:
                c.execute(
                    "UPDATE usage_attempt SET outcome='HTTP_ERROR',http_status=%s WHERE id=%s",
                    (resp.status_code, attempt),
                )
        resp.raise_for_status()
        data = resp.json()
    usage = data.get("usage", {}).get("total_tokens")
    if isinstance(usage, int) and usage >= 0:
        with db() as c:
            c.execute(
                "UPDATE model_budget SET tokens=tokens+%s WHERE campaign='project-v1'",
                (usage - reserve,),
            )
    with db() as c:
        c.execute(
            "UPDATE usage_attempt SET tokens=%s,estimated=%s,outcome='RECEIVED' WHERE id=%s",
            (
                usage if isinstance(usage, int) else reserve,
                not isinstance(usage, int),
                attempt,
            ),
        )
    content = (data["choices"][0]["message"].get("content") or "").strip()
    # Strip any accidental <think>...</think> block if present
    content = re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL).strip()
    return content, model


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    raw = m.group(1) if m else text
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(raw[start : end + 1])
    return json.loads(raw)


async def handle_copilot(payload: dict) -> dict:
    action = payload.get("action")
    if action == "chat":
        from .guardrails import check_and_record

        store_ctx = payload.get("context") or {}
        policies = payload.get("policies") or []
        history = payload.get("messages") or []
        last_user = next(
            (str(m.get("content") or "") for m in reversed(history) if m.get("role") == "user"),
            "",
        )
        verdict = check_and_record(
            last_user,
            surface="merchant_copilot",
            owner=str(store_ctx.get("store_name") or "merchant"),
        )
        if verdict.blocked:
            return {"reply": verdict.reply, "model": "guardrail"}
        mem_block = ""
        merchant_owner = str(store_ctx.get("owner") or "")
        if merchant_owner:
            try:
                from .memory import (
                    format_memory_prompt,
                    ingest_conversation_turn,
                    recall_memories,
                )

                ingest_conversation_turn(merchant_owner, last_user, scope="merchant")
                recalled = recall_memories(merchant_owner, last_user, scope="merchant", limit=5, touch=True)
                mem_block = format_memory_prompt(recalled, scope="merchant")
            except (OSError, ValueError, RuntimeError, KeyError, TypeError):
                mem_block = ""
        playbook_block = ""
        try:
            from .ace_playbook import format_playbook_prompt

            playbook_block = format_playbook_prompt(scope="merchant", limit=4)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError):
            playbook_block = ""
        ops_live_block = ""
        if merchant_owner:
            import psycopg

            from .db import db as _db

            try:
                with _db() as _c:
                    t_rows = _c.execute(
                        """SELECT buyer_owner, product_name, preferred_date, time_slot
                           FROM store_trial_booking
                           WHERE merchant_owner=%s AND status='CONFIRMED'
                           ORDER BY preferred_date ASC, created_at DESC LIMIT 4""",
                        (merchant_owner,),
                    ).fetchall()
                    store_row = _c.execute(
                        "SELECT id FROM merchant_store WHERE owner=%s AND shop='mall' LIMIT 1",
                        (merchant_owner,),
                    ).fetchone()
                    w_rows = []
                    if store_row:
                        w_rows = _c.execute(
                            """SELECT w.product_name, COUNT(*) AS cnt
                               FROM price_stock_watch w
                               JOIN (SELECT DISTINCT product_id FROM product_image WHERE store_id=%s) pi
                                 ON pi.product_id = w.product_id
                               WHERE w.active = TRUE
                               GROUP BY w.product_name
                               ORDER BY cnt DESC LIMIT 4""",
                            (store_row["id"],),
                        ).fetchall()
                parts = []
                if t_rows:
                    parts.append(
                        "【近期已确认线下到店试音预约】\n"
                        + "\n".join(
                            f"- {r['preferred_date']} {r['time_slot']} · 乐手 {r['buyer_owner']} 预约试音《{r['product_name']}》"
                            for r in t_rows
                        )
                    )
                if w_rows:
                    parts.append(
                        "【本店买家降价/到货订阅需求】\n"
                        + "\n".join(f"- 《{r['product_name']}》：{r['cnt']} 位买家订阅提醒" for r in w_rows)
                    )
                if parts:
                    ops_live_block = "\n\n" + "\n\n".join(parts)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError, psycopg.Error):
                ops_live_block = ""
        from .speculative_router import route_merchant_tier0

        tier0_hit = route_merchant_tier0(
            last_user,
            store_name=str(store_ctx.get("store_name") or "本店"),
            ops_live_block=ops_live_block,
            store_ctx=store_ctx,
        )
        if tier0_hit is not None:
            return tier0_hit
        system_prompt = (
            "你是 CC Shop 器乐与音频商城的「商家运营 Copilot 助手」，专门服务认证乐器行店主与技师。\n"
            "你必须严格依据下方提供的实时店铺经营快照和 CC Shop 器乐售后政策回答，禁止编造不存在的订单号、金额、库存或政策条款。\n"
            "回答要求：专业、务实、条理清晰（善用要点列表），给出可直接执行的经营建议、补货提醒、备货调校要点或买家沟通话术。\n\n"
            f"【当前店铺实时经营快照】\n{json.dumps(_compact_store_ctx(store_ctx), ensure_ascii=False, indent=2)}\n\n"
            f"{playbook_block + chr(10) + chr(10) if playbook_block else ''}"
            f"【相关 CC Shop 器乐售后政策条款】\n{json.dumps(policies, ensure_ascii=False, indent=2)}"
            + ops_live_block
            + mem_block
        )
        msgs = [{"role": "system", "content": system_prompt}]
        for item in history[-10:]:
            role = item.get("role")
            content = str(item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:2000]})
        try:
            reply, model = await _chat_complete(msgs, task="merchant-copilot:chat", max_tokens=1000, temperature=0.3)
        except ModelRateLimited:
            reply, model = _copilot_fallback_reply(store_ctx, ops_live_block), "live-snapshot-fallback"
        return {"reply": reply, "model": model}

    if action == "review_return":
        claim = payload.get("claim") or {}
        policies = payload.get("policies") or []
        store_name = payload.get("store_name") or "本店"
        system_prompt = (
            "你是 CC Shop 器乐商城的商家售后审单顾问。请根据退货申请事实和 CC Shop 器乐售后政策，"
            "为乐器行店主输出严谨的审核建议（最终决定由店主本人人工点击确认，你只做辅助分析）。\n"
            "必须仅输出一个合法 JSON 对象，字段如下：\n"
            "{\n"
            '  "recommendation": "approve" | "reject" | "need_info",\n'
            '  "risk_level": "low" | "medium" | "high",\n'
            '  "policy_citations": ["条款号 条款标题"],\n'
            '  "reasoning": "100字以内的专业核查理由，结合乐器品类的外观/配件/消耗品边界分析",\n'
            '  "suggested_buyer_note": "可直接发给买家的礼貌专业说明（120字以内，含寄回防震打包提醒或具体核验原因）"\n'
            "}"
        )
        user_prompt = (
            f"店铺名称：{store_name}\n"
            f"退货申请详情：{json.dumps(claim, ensure_ascii=False)}\n"
            f"适用售后政策：{json.dumps(policies, ensure_ascii=False)}"
        )
        raw, model = await _chat_complete(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            task="merchant-copilot:review_return",
            max_tokens=600,
            temperature=0.2,
        )
        try:
            parsed = _extract_json(raw)
        except ValueError:
            parsed = {
                "recommendation": "need_info",
                "risk_level": "medium",
                "policy_citations": [f"{p['clause']} {p['title']}" for p in policies[:2]],
                "reasoning": raw[:220] or "请核对乐器外观照片、原装配件与申请原因后再决定。",
                "suggested_buyer_note": "您好，我们已收到您的售后申请，烦请保持原装琴箱及配件完整，核对后将尽快为您办理。",
            }
        parsed["model"] = model
        return parsed

    if action == "draft_copy":
        name = payload.get("name", "")
        brand = payload.get("brand", "")
        category = payload.get("category", "")
        variant = payload.get("variant", "")
        system_prompt = (
            "你是资深乐器行商品文案与制琴技师。请根据用户提供的乐器名称、品牌、分类和规格，生成真实、专业、无浮夸感、无营销垃圾词的中文商品简介与出货调校提示。\n"
            "仅输出一个合法 JSON 对象：\n"
            '{"description": "80-160字专业器乐卖点简介（突出材质/发声结构/适用风格与附赠保障，严禁捏造未提及的具体数字参数）", '
            '"setup_note": "50字以内给买家的出货调校/备货提示模板"}'
        )
        user_prompt = f"商品名称：{name}\n品牌：{brand}\n分类：{category}\n规格：{variant}"
        raw, model = await _chat_complete(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            task="merchant-copilot:draft_copy",
            max_tokens=450,
            temperature=0.45,
        )
        try:
            parsed = _extract_json(raw)
        except ValueError:
            parsed = {
                "description": f"{brand} {name}（{variant}），适合日常练习与舞台/录音室演奏，发货前由认证乐器行技师完成基础音准与外观质检。",
                "setup_note": "出货前已完成基础音准、外观及配件清点，支持原厂防震包装或门店试音提货。",
            }
        parsed["description"] = str(parsed.get("description") or "")[:235]
        parsed["setup_note"] = str(parsed.get("setup_note") or "")[:200]
        parsed["model"] = model
        return parsed

    if action == "draft_ticket_reply":
        store_name = payload.get("store_name") or "认证乐器行"
        ticket = payload.get("ticket") or {}
        policies = payload.get("policies") or []
        system_prompt = (
            f"你是 CC Shop 入驻商家「{store_name}」的资深乐器技师与售后客服。"
            "请根据买家工单对话记录和 CC Shop 器乐售后政策，拟定一段专业、礼貌、有温度且严格遵守政策边界的回复草稿（180字以内）。"
            "不要承诺无法核实的退款到账时间或私下赔付；直接输出回复正文，不要加引号或多余前缀。"
        )
        user_prompt = (
            f"工单记录：{json.dumps(ticket, ensure_ascii=False)}\n"
            f"参考政策：{json.dumps(policies, ensure_ascii=False)}"
        )
        reply, model = await _chat_complete(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            task="merchant-copilot:draft_ticket_reply",
            max_tokens=450,
            temperature=0.35,
        )
        return {"draft": reply[:1400], "model": model}

    raise ValueError(f"Unsupported merchant copilot action: {action}")
