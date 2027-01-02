"""Offline unit tests for the modularized LangGraph agent components."""

import time
from types import SimpleNamespace

import pytest
from langgraph.graph import END

from aftercare import agent, agent_grounding, agent_llm, agent_loop


def test_agent_reexports_backwards_compatible_api():
    for attr in (
        "SYSTEM",
        "ModelContextLimit",
        "ModelRateLimited",
        "RunContext",
        "State",
        "build_graph",
        "compact_evidence",
        "completion",
        "db",
        "grounded_reply",
        "httpx",
        "model_task",
        "provider_delay",
        "published",
        "run",
        "system_context",
    ):
        assert hasattr(agent, attr), f"missing re-export: {attr}"
    assert agent.model_task is agent_llm.model_task
    assert agent.ModelRateLimited is agent_llm.ModelRateLimited


def test_provider_delay_bounds_and_invalid_headers():
    assert agent_llm.provider_delay(None) == 60
    assert agent_llm.provider_delay("15") == 60
    assert agent_llm.provider_delay("180") == 180
    assert agent_llm.provider_delay("not-a-date") == 60


def test_grounded_reply_blocks_unverified_urls_and_distinguishes_receipt_from_refund():
    blocked = agent_grounding.grounded_reply(
        "请点击 https://fake.example/confirm 确认",
        {
            "search_orders": {
                "ok": True,
                "data": [{"order_sn": "AC900100", "status": "已完成"}],
            },
            "get_shop_capabilities": {"ok": True, "data": {}},
        },
    )
    assert "https://" not in blocked
    assert "AC900100" in blocked

    receipt = agent_grounding.grounded_reply(
        "已退款",
        {
            "commit_return_application": {
                "ok": True,
                "data": {"state": "SUCCEEDED", "application": "700110"},
            },
            "get_after_sales_application": {
                "ok": True,
                "data": {"status": "待商家审核"},
            },
        },
    )
    assert "700110" in receipt
    assert "待商家审核" in receipt
    assert "不是退款到账通知" in receipt


def test_grounded_reply_prioritizes_opened_ticket_number():
    reply = agent_grounding.grounded_reply(
        "普通说明",
        {
            "create_handoff": {"ok": True, "data": {"ticket_ref": "T-9001"}},
            "search_orders": {"ok": True, "data": []},
        },
    )
    assert "T-9001" in reply


def test_route_handles_grounding_tools_end_and_budget():
    ctx = SimpleNamespace(start=time.monotonic())
    assert agent_loop.route(ctx, {"needs_grounding": True, "calls": [], "decisions": 1}) == "decision"
    assert agent_loop.route(ctx, {"needs_grounding": False, "calls": [], "decisions": 1}) == END
    assert (
        agent_loop.route(
            ctx,
            {"needs_grounding": False, "calls": [{"id": "1"}], "decisions": 2},
        )
        == "tools"
    )
    with pytest.raises(ValueError, match="预算"):
        agent_loop.route(
            ctx,
            {"needs_grounding": False, "calls": [{"id": "1"}], "decisions": 8},
        )



def test_wave_q1_multi_intent_ai_fixes():
    from aftercare import conversation, critic, model_context, speculative_router

    # 1. Combined gear + signal-chain + policy query must NOT be hijacked by single-keyword shopping shortcut
    q_complex = "预算 5000 左右，想在宿舍录人声，推荐一款电容麦并告诉我还需要配什么声卡或线材，另外这家退货政策怎么算？"
    assert conversation.shopping_request(q_complex) is None
    assert conversation.shopping_request("我想买一把电吉他，预算 3000-8000，主要用于舞台乐队演出") is None
    # Simple single-item shopping queries still work cleanly
    assert conversation.shopping_request("推荐雷蛇鼠标")["keyword"] == "雷蛇鼠标"
    assert conversation.shopping_request("推荐50元以内的鼠标")["max_price_cents"] == 5000

    # 2. MAV Critic repairs both missing 48V phantom guidance AND missing return policy on combined queries
    v = critic.verify_and_reflect(
        "推荐 Audio-Technica AT4040 电容麦，人声解析细腻。",
        user_query=q_complex,
        evidence={},
        record=False,
    )
    assert v.verdict == "REPAIRED"
    assert "MISSING_48V_PHANTOM_COMPATIBILITY_NOTE" in v.issues
    assert "MISSING_RETURN_POLICY_ANSWER" in v.issues
    assert "48V" in v.final_reply and "7 天内" in v.final_reply

    # 3. Merchant Tier-0 composes BOTH trials AND low-stock SKUs in one multi-intent reply
    hit = speculative_router.route_merchant_tier0(
        "查看最近的预约试琴和缺货商品",
        store_name="声景 Pro Audio 录音棚设备馆",
        ops_live_block="【近期已确认线下到店试音预约】\n- 2026-12-30 14:00 · 乐手 demo1 预约试音《Neve 1073SPX》",
        store_ctx={
            "overview": {"pending_orders": 4, "pending_returns": 2, "low_stock_skus": 2},
            "low_stock": [
                {"name": "Neumann U 87 Ai", "variant": "镍色", "sku": "SKU-U87", "available_stock": 0, "price_yuan": 24999.0},
                {"name": "SSL 2+ MkII", "variant": "标准版", "sku": "SKU-SSL2", "available_stock": 3, "price_yuan": 2399.0},
            ],
        },
    )
    assert hit is not None
    assert "Neve 1073SPX" in hit["reply"]
    assert "Neumann U 87 Ai" in hit["reply"]
    assert "已售罄" in hit["reply"]
    assert "仅剩 3 件" in hit["reply"]

    # 4. Intent-aware schema pruning shrinks tool payload cleanly
    dummy_schemas = [
        {"type": "function", "function": {"name": n, "parameters": {"type": "object", "properties": {}}}}
        for n in [
            "search_products",
            "get_product",
            "search_after_sales_policy",
            "build_instrument_rig",
            "plan_pickup_route",
            "check_delivery_eta_and_weather",
            "get_cart",
            "apply_cart_command",
            "create_service_request",
            "prepare_return_application",
        ]
    ]
    pruned = model_context.schemas_for_model(dummy_schemas, goal="推荐一款电容麦和声卡")
    pruned_names = {e["function"]["name"] for e in pruned}
    assert {"search_products", "get_product", "search_after_sales_policy", "build_instrument_rig"} <= pruned_names
    assert "plan_pickup_route" not in pruned_names
    assert "apply_cart_command" not in pruned_names



def test_wave_q4_price_scale_and_xlr_cable_critic():
    from aftercare import catalog, critic

    assert catalog._SEARCH_SYNONYMS["电容麦"] == "电容"
    assert catalog._SEARCH_SYNONYMS["卡农线"] == "XLR"

    # 10x price-scale hallucination auto-repair (¥540 -> ¥54.00) + 6.35mm guitar cable on condenser mic repair
    v = critic.verify_and_reflect(
        "推荐 Audio-Technica AT2020 电容麦，线材可选 CC Shop 6.35mm 编织乐器音频线，售价 ¥540，搭配 48V 声卡使用。",
        user_query="推荐一款电容麦和线材",
        evidence={
            "search_products": {
                "ok": True,
                "data": {
                    "items": [
                        {"id": 84001, "name": "CC Shop 6.35mm 编织乐器音频线", "price_cents": 5400}
                    ]
                },
            }
        },
        record=False,
    )
    assert v.verdict == "REPAIRED"
    assert "¥54.00" in v.final_reply and "¥540" not in v.final_reply
    assert any(x.startswith("PRICE_SCALE_CORRECTED") for x in v.issues)
    assert "WRONG_CABLE_TYPE_635MM_FOR_CONDENSER" in v.issues
    assert "无法传输 48V" in v.final_reply


def test_wave_q6_kg_and_compact_tool():
    from aftercare import agent_loop, critic, gear_kg

    # Closed vs open headphones + XLR vs 6.35mm guitar cables
    assert gear_kg.classify_product_role("Canare L-4E6S 四芯屏蔽平衡卡农 XLR 专业话筒线") == "studio_stand_acc"
    assert gear_kg.classify_product_role("Mogami Gold Studio-10 录音棚级平衡卡农 XLR 话筒音频线") == "studio_stand_acc"
    assert gear_kg.classify_product_role("Mogami Gold 2524 3米无氧铜镀金吉他连接线") == "case_stand_care"
    assert gear_kg.classify_product_role("Beyerdynamic DT 770 Pro 封闭式录音监听耳机") == "closed_studio_headphones"
    assert gear_kg.classify_product_role("Sony MDR-MV1 开放式空间音频参考监听耳机") == "studio_headphones"
    assert gear_kg.classify_product_role("监听耳机丝绒替换耳罩") == "case_stand_care"
    assert gear_kg.classify_product_role("Walrus Audio ACS1 MKII 立体声多箱模双通道直录与耳机练琴单块") == "guitar_fx"

    # Compact tool JSON strips verbose boilerplate while retaining essential price/variant fields
    raw_tool = {
        "ok": True,
        "data": {
            "query": "电容麦",
            "coverage": "very long boilerplate",
            "ranking": "ranking text",
            "browse_url": "/?q=test",
            "items": [
                {
                    "id": 84820,
                    "name": "Audio-Technica AT2020",
                    "brand": "Audio-Technica",
                    "price_cents": 79900,
                    "price_yuan": "¥799.00",
                    "available": True,
                    "url": "/products/84820",
                    "summary": "long summary",
                    "specifications": [{"key": "a", "value": "b"}] * 10,
                    "specification_note": "note",
                    "variants": [
                        {"sku": "SKU1", "label": "标准版", "price_cents": 79900, "price_yuan": "¥799.00", "stock": 10, "attributes": [{"key": "k", "value": "v"}]}
                    ],
                }
            ],
        },
    }
    compact = agent_loop._compact_tool_for_model("search_products", raw_tool)
    assert compact["ok"] is True
    assert "coverage" not in compact["data"]
    it = compact["data"]["items"][0]
    assert it["price_yuan"] == "¥799.00"
    assert "specifications" not in it
    assert "attributes" not in it["variants"][0]

    # Critic catches Mogami Gold 2524 guitar cable recommended for condenser mic
    v = critic.verify_and_reflect(
        "推荐 Audio-Technica AT2020（¥799.00）配合 48V 声卡，线材可选 Mogami Gold 2524。",
        user_query="推荐一款电容麦和线材",
        record=False,
    )
    assert "WRONG_CABLE_TYPE_635MM_FOR_CONDENSER" in v.issues
    assert "XLR" in v.final_reply


def test_wave_q7_critic_bundle_and_kg_isolation():
    from aftercare import critic, gear_kg, semantic_cache

    # Monitor isolation stand is separated from vocal reflection shields
    assert gear_kg.classify_product_role("IsoAcoustics ISO-155 专业监听音箱声学隔离减震架") == "monitor_isolation"
    assert gear_kg.classify_product_role("sE Electronics RF-X 轻量化多密度专业人声声学防反射罩") == "acoustic_treatment"

    # Critic catches bundle total exceeding budget + strips pre-sale confirm boilerplate + enriches P01-1
    draft = (
        "推荐 Audio-Technica AT2020（¥799.00）、Focusrite Vocaster Two（¥2,299.00）"
        "与 Canare L-4E6S XLR 话筒线（¥168.00），支持 48V 幻象供电和 7天试音退换政策。"
        "具体退货期限和政策细节请在确认页核对商品、原因与参考金额后，本人确认退货方案。"
    )
    verdict = critic.verify_and_reflect(
        draft,
        user_query="我想在宿舍录人声，预算3000元以内，推荐一款电容麦和声卡线材，顺便问下几天能退货？",
        record=False,
    )
    assert "PRESALE_CONFIRM_BOILERPLATE_STRIPPED" in verdict.issues
    assert "请在确认页核对" not in verdict.final_reply
    assert "P01-1" in verdict.final_reply
    assert any(i.startswith("BUNDLE_TOTAL_") for i in verdict.issues)
    assert "预算核对" in verdict.final_reply

    # RIG_CACHE included in semantic_cache stats & invalidation
    semantic_cache.RIG_CACHE.put("test-rig", {"ok": True}, ttl_seconds=30.0, compute_ms=500.0)
    assert semantic_cache.RIG_CACHE.get("test-rig") == {"ok": True}
    stats = semantic_cache.cache_stats()
    assert "rig" in stats and stats["rig"]["hits"] >= 1
    cleared = semantic_cache.invalidate_all()
    assert "rig_cleared" in cleared


def test_wave_q8_presale_strip_and_cable_guard():
    from aftercare import critic

    draft = (
        "推荐 Audio-Technica AT2020（¥799.00）、Focusrite Scarlett 2i2 Gen 4（¥1,499.00）"
        "与 Canare L-4E6S XLR（¥168.00），支持 48V 幻象供电，7天试音退换。"
        "您可以在确认页核对商品、退货原因与参考金额后，本人确认退货申请。"
    )
    v = critic.verify_and_reflect(
        draft,
        user_query="预算3000元以内，推荐电容麦和声卡线材，顺便问下如果不满意几天能退货？",
        record=False,
    )
    assert "PRESALE_CONFIRM_BOILERPLATE_STRIPPED" in v.issues
    assert "确认页核对" not in v.final_reply
    assert "P01-1" in v.final_reply
    # Bundle total 799 + 1499 + 168 = 2466 <= 3000 -> should NOT trigger budget overrun!
    assert not any(i.startswith("BUNDLE_TOTAL_") for i in v.issues)


def test_wave_q10_geo_order_pruning_and_sku_parity():
    from aftercare import agent_loop, merchant_intel, model_context

    fake_schemas = [
        {"function": {"name": n, "parameters": {}}}
        for n in (
            "plan_pickup_route",
            "list_pickup_stores",
            "search_orders",
            "get_order",
            "search_products",
            "compare_products",
            "build_instrument_rig",
        )
    ]
    pruned = model_context.schemas_for_model(
        fake_schemas,
        goal="我在上海静安寺附近，想查一下最近的木鸣吉他工坊门店地址和怎么开车去，顺便帮我查下我买过的 Taylor 吉他订单",
    )
    names = {s["function"]["name"] for s in pruned}
    assert {"plan_pickup_route", "list_pickup_stores", "search_orders", "get_order"} <= names
    assert "search_products" not in names
    assert "build_instrument_rig" not in names

    compact = agent_loop._compact_tool_for_model(
        "list_pickup_stores",
        {
            "ok": True,
            "data": {
                "count": 1,
                "stores": [
                    {
                        "name": "木鸣吉他与贝斯工坊",
                        "city": "上海市",
                        "address": "上海市静安区",
                        "hours": "10:00-21:00",
                        "amap_nav_url": "https://uri.amap.com/very/long/url",
                    }
                ],
            },
        },
    )
    assert "amap_nav_url" not in compact["data"]["stores"][0]
    assert compact["data"]["stores"][0]["name"] == "木鸣吉他与贝斯工坊"

    sku_rows = [
        {"product_id": 100 + i, "name": f"Gear {i}", "sku_code": f"S{i}", "available_stock": 2, "price_cents": 10000}
        for i in range(5)
    ]
    intel = merchant_intel.build_merchant_intelligence(
        owner="test_merchant",
        store_id="00000000-0000-0000-0000-000000000000",
        store_name="Test Shop",
        catalog_items=[],
        sku_low_stock=sku_rows,
    )
    assert intel["low_stock_count"] == 5


def test_wave_q11_critic_order_completeness():
    from aftercare import critic

    ev = {
        "search_orders": {
            "ok": True,
            "data": [{"order_sn": "SW202612130013", "status": "已发货", "order_ref": "950013"}],
        }
    }
    v = critic.verify_and_reflect(
        "木鸣吉他与贝斯工坊位于上海市静安区愚园路，营业时间 10:00–21:00。",
        user_query="顺便帮我查下我买过的 Taylor 吉他订单",
        evidence=ev,
        record=False,
    )
    assert "MISSING_RETRIEVED_ORDER_SUMMARY" in v.issues
    assert "SW202612130013" in v.final_reply


def test_wave_q12_merchant_sku_price_fallback():
    from aftercare import merchant_intel

    sku_rows = [
        {"product_id": 84820, "name": "AT2020", "sku": "SKU-AT2020", "available_stock": 2, "price_yuan": 799.0}
    ]
    intel = merchant_intel.build_merchant_intelligence(
        owner="test_merchant",
        store_id="00000000-0000-0000-0000-000000000000",
        store_name="Test Shop",
        catalog_items=[],
        sku_low_stock=sku_rows,
    )
    assert intel["low_stock_items"][0]["price_cents"] == 79900
    assert intel["low_stock_items"][0]["sku_code"] == "SKU-AT2020"
