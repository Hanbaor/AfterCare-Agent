"""Merchant-side Operations Copilot Agent (runs inside worker role with isolated LLM credentials)."""

import json
import os
import re
import httpx

from .config import required


def _llm_config():
    return (
        required("LLM_BASE_URL").rstrip("/"),
        required("LLM_API_KEY"),
        required("LLM_MODEL"),
        os.getenv("LLM_ENABLE_THINKING", "false").lower() == "true",
    )


async def _chat_complete(messages, *, max_tokens=900, temperature=0.35):
    base, api_key, model, thinking = _llm_config()
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if not thinking:
        payload["enable_thinking"] = False
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
    content = (data["choices"][0]["message"].get("content") or "").strip()
    # Strip any accidental <think>...</think> block if present
    content = re.sub(r"<think>.*?</think>\s*", "", content, flags=re.S).strip()
    return content, model


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    raw = m.group(1) if m else text
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(raw[start : end + 1])
    return json.loads(raw)


async def handle_copilot(payload: dict) -> dict:
    action = payload.get("action")
    if action == "chat":
        store_ctx = payload.get("context") or {}
        policies = payload.get("policies") or []
        history = payload.get("messages") or []
        system_prompt = (
            "你是 CC Shop 器乐与音频商城的「商家运营 Copilot 助手」，专门服务认证乐器行店主与技师。\n"
            "你必须严格依据下方提供的实时店铺经营快照和 CC Shop 器乐售后政策回答，禁止编造不存在的订单号、金额、库存或政策条款。\n"
            "回答要求：专业、务实、条理清晰（善用要点列表），给出可直接执行的经营建议、补货提醒、备货调校要点或买家沟通话术。\n\n"
            f"【当前店铺实时经营快照】\n{json.dumps(store_ctx, ensure_ascii=False, indent=2)}\n\n"
            f"【相关 CC Shop 器乐售后政策条款】\n{json.dumps(policies, ensure_ascii=False, indent=2)}"
        )
        msgs = [{"role": "system", "content": system_prompt}]
        for item in history[-10:]:
            role = item.get("role")
            content = str(item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:2000]})
        reply, model = await _chat_complete(msgs, max_tokens=1000, temperature=0.3)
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
            max_tokens=600,
            temperature=0.2,
        )
        try:
            parsed = _extract_json(raw)
        except Exception:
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
            max_tokens=450,
            temperature=0.45,
        )
        try:
            parsed = _extract_json(raw)
        except Exception:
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
            max_tokens=450,
            temperature=0.35,
        )
        return {"draft": reply[:1400], "model": model}

    raise ValueError(f"Unsupported merchant copilot action: {action}")
