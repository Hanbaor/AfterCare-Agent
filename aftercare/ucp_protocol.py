"""2026 Open Agentic Commerce Protocol Stack: A2A Agent Card (/.well-known/agent.json) & Google/Shopify UCP Manifest (/.well-known/ucp)."""

from __future__ import annotations

import os
from typing import Annotated, Any

from fastapi import APIRouter, Query

from . import gear_kg, semantic_catalog
from .db import db
from .product_images import cover_images

router = APIRouter(tags=["agentic-commerce-protocols"])


def _origin() -> str:
    return (os.getenv("PUBLIC_ORIGIN") or "https://aftercare.ccatelier.top").rstrip("/")


@router.get("/.well-known/agent.json")
def a2a_agent_card() -> dict[str, Any]:
    """Official A2A (Agent-to-Agent) Protocol v0.3 Discovery Agent Card for CC Shop."""
    base = _origin()
    with db() as c:
        prod_cnt = int(c.execute("SELECT COUNT(*) AS n FROM product_embedding").fetchone()["n"] or 0)
        kg_cnt = int(c.execute("SELECT COUNT(*) AS n FROM gear_kg_edge").fetchone()["n"] or 0)
    return {
        "protocolVersion": "0.3.0",
        "name": "CC Shop Musical Instruments Agent",
        "description": (
            f"Flagship musical instrument & pro audio marketplace agent ({prod_cnt} real in-stock instruments, "
            f"{kg_cnt} HippoRAG-2 gear compatibility edges, CoALA bi-temporal memory, AP2 HMAC-SHA256 mandates, "
            "A2A merchant negotiation, and O2O offline trial bookings)."
        ),
        "url": base,
        "provider": {
            "organization": "CC Shop · 器乐商城",
            "url": base,
        },
        "version": "2026.12",
        "documentationUrl": f"{base}/policy",
        "capabilities": {
            "streaming": True,
            "pushNotifications": True,
            "stateTransitionHistory": True,
            "extensions": [
                {"uri": "urn:ucp:commerce:v1", "description": "Universal Commerce Protocol catalog & discovery"},
                {"uri": "urn:ap2:mandate:hmac-sha256:v1", "description": "Cryptographic AP2 delegation mandates"},
                {"uri": "urn:a2ui:declarative-widgets:v1", "description": "Declarative A2UI + MCP Elicitation widgets"},
                {"uri": "urn:otel:gen_ai:v1.30", "description": "OpenTelemetry GenAI semantic conventions"},
            ],
        },
        "authentication": {
            "schemes": ["BearerJWT", "SessionCookieCSRF"],
            "tokenEndpoint": f"{base}/api/v1/auth/token",
        },
        "defaultInputModes": ["text/plain", "application/json", "audio/speech"],
        "defaultOutputModes": ["text/markdown", "application/json", "application/vnd.a2ui+json"],
        "skills": [
            {
                "id": "semantic_product_discovery",
                "name": "Hybrid pgvector + Neural Rerank Product Search",
                "description": "Search 600+ real musical instruments & pro audio gear via 512d BGE ONNX + Jieba RRF + BGE-Reranker-v2-M3.",
                "tags": ["search", "rag", "music", "pgvector"],
                "endpoint": f"{base}/api/catalog/semantic-search",
            },
            {
                "id": "hipporag2_gear_compatibility",
                "name": "HippoRAG 2 Multi-Hop Gear Compatibility Graph",
                "description": "Personalized PageRank traversal over musical signal-chain compatibility triples (REQUIRES, PAIRS_WITH, UPGRADES_WITH).",
                "tags": ["knowledge-graph", "hipporag2", "compatibility"],
                "endpoint": f"{base}/api/kg/product/{{product_id}}",
            },
            {
                "id": "signal_chain_rig_architect",
                "name": "Budget-Constrained Signal-Chain Rig Architect",
                "description": "Assemble multi-slot compatible instrument rigs strictly under buyer budget with CoALA memory fusion.",
                "tags": ["bundle", "rig", "knapsack", "coala"],
                "endpoint": f"{base}/api/agent/rig-builder",
            },
            {
                "id": "side_by_side_comparator",
                "name": "Grounded Instrument Side-by-Side Comparator",
                "description": "Compare 2-3 instruments across structured specs, live pricing, verified musician ratings & CoALA preferences.",
                "tags": ["compare", "specs", "reviews"],
                "endpoint": f"{base}/api/agent/compare",
            },
            {
                "id": "a2a_after_sales_negotiation",
                "name": "A2A Buyer-Merchant After-Sales Negotiation (AP2 Signed)",
                "description": "Structured multi-round after-sales negotiation backed by HMAC-SHA256 AP2 mandates and human confirmation.",
                "tags": ["a2a", "ap2", "returns", "aftercare"],
                "endpoint": f"{base}/api/a2a/negotiations",
            },
            {
                "id": "o2o_trial_booking",
                "name": "O2O In-Store Musical Instrument Trial Reservation",
                "description": "Book in-person showroom trial sessions across 6 certified partner music stores with Amap navigation.",
                "tags": ["o2o", "booking", "amap", "showroom"],
                "endpoint": f"{base}/api/trials",
            },
        ],
    }


@router.get("/.well-known/ucp")
def ucp_manifest() -> dict[str, Any]:
    """Official Universal Commerce Protocol (UCP v1.0) Storefront Discovery Manifest."""
    base = _origin()
    with db() as c:
        prod_cnt = int(c.execute("SELECT COUNT(*) AS n FROM product_embedding").fetchone()["n"] or 0)
        store_cnt = int(
            c.execute("SELECT COUNT(*) AS n FROM merchant_store WHERE shop='mall' AND status='APPROVED'").fetchone()["n"]
            or 0
        )
    return {
        "ucp_version": "1.0",
        "merchant": {
            "name": "CC Shop · 专业器乐与音频商城",
            "domain": base,
            "currency": "CNY",
            "locales": ["zh-CN"],
            "verified_partner_stores": store_cnt,
            "active_catalog_count": prod_cnt,
        },
        "capabilities": [
            "catalog.search.hybrid",
            "catalog.compatibility.graph",
            "catalog.compare",
            "catalog.rig_bundle",
            "fulfillment.shipping.amap_eta",
            "fulfillment.pickup.in_store",
            "o2o.trial_booking",
            "aftercare.return_draft.human_in_the_loop",
            "aftercare.a2a_negotiation.ap2_mandate",
        ],
        "endpoints": {
            "agent_card": f"{base}/.well-known/agent.json",
            "catalog_feed": f"{base}/api/ucp/catalog",
            "semantic_search": f"{base}/api/catalog/semantic-search",
            "gear_knowledge_graph": f"{base}/api/kg/product/{{product_id}}",
            "rig_builder": f"{base}/api/agent/rig-builder",
            "comparator": f"{base}/api/agent/compare",
            "store_locations": f"{base}/api/shipping/stores",
            "return_policy": f"{base}/api/policy",
        },
        "trust": {
            "delegation_protocol": "AP2-Mandate/1.0 (HMAC-SHA256)",
            "write_confirmation": "explicit_user_approval_required",
            "return_window_days": 7,
        },
    }


@router.get("/api/ucp/catalog")
def ucp_catalog_feed(
    q: Annotated[str, Query(max_length=120)] = "",
    category: Annotated[str, Query(max_length=40)] = "",
    max_price_cents: Annotated[int | None, Query(ge=0, le=100000000)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> dict[str, Any]:
    """UCP v1.0 machine-readable product feed for external shopping agents."""
    base = _origin()
    if q.strip():
        res = semantic_catalog.hybrid_product_search(
            q.strip(),
            limit=limit,
            category=category,
            max_price_cents=max_price_cents,
        )
        raw_items = res.get("items") or []
        return {
            "ucp_version": "1.0",
            "query": q.strip(),
            "count": len(raw_items),
            "products": [
                {
                    "id": str(it["id"]),
                    "title": it["name"],
                    "brand": it.get("brand") or "CC Shop",
                    "category": it.get("category") or "",
                    "price": {
                        "amount_cents": int(it.get("price_cents") or 0),
                        "currency": "CNY",
                    },
                    "availability": "in_stock",
                    "kg_role": gear_kg.classify_product_role(it["name"], it.get("category") or ""),
                    "url": f"{base}/products/{it['id']}",
                    "image_url": f"{base}{it['image_url']}" if it.get("image_url") else "",
                }
                for it in raw_items
            ],
        }

    where = ["1=1"]
    params: list[Any] = []
    if category and category != "全部":
        where.append("category = %s")
        params.append(category)
    if max_price_cents is not None:
        where.append("price_cents <= %s")
        params.append(max_price_cents)
    params.append(limit)
    with db() as c:
        rows = c.execute(
            f"""SELECT product_id, title, brand, category, price_cents
                FROM product_embedding
                WHERE {' AND '.join(where)}
                ORDER BY product_id DESC
                LIMIT %s""",
            params,
        ).fetchall()
    pids = [int(r["product_id"]) for r in rows]
    covers = cover_images(pids) if pids else {}
    return {
        "ucp_version": "1.0",
        "query": "",
        "count": len(rows),
        "products": [
            {
                "id": str(r["product_id"]),
                "title": r["title"],
                "brand": r["brand"] or "CC Shop",
                "category": r["category"] or "",
                "price": {"amount_cents": int(r["price_cents"] or 0), "currency": "CNY"},
                "availability": "in_stock",
                "kg_role": gear_kg.classify_product_role(r["title"], r["category"] or ""),
                "url": f"{base}/products/{r['product_id']}",
                "image_url": f"{base}{covers[int(r['product_id'])]}" if int(r["product_id"]) in covers else "",
            }
            for r in rows
        ],
    }
