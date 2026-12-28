"""2026 Stateless Streamable HTTP MCP Server Gateway (AAIF / MCP 2026-07-28 Spec).

Exposes CC Shop's read-only catalog search, HippoRAG 2 gear compatibility graph,
Signal-Chain Rig Architect, cache-annotated Resources, and Skills-over-MCP Prompts
over stateless HTTP JSON-RPC 2.0 at POST /mcp (+ discovery card at /.well-known/mcp.json).
"""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from . import gear_kg, policy, rig_architect, semantic_catalog
from .db import db
from .rate_limit import enforce_rate_limit

router = APIRouter(tags=["mcp-streamable-http"])

MCP_PROTOCOL_VERSION = "2026-07-28"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_instruments",
        "description": "Hybrid 512d BGE ONNX pgvector + Jieba RRF search across 608 real musical instruments & pro audio gear.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language search query in Chinese or English"},
                "category": {"type": "string", "description": "Optional category filter"},
                "max_price_yuan": {"type": "integer", "description": "Optional budget ceiling in CNY"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 12, "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "gear_compatibility_graph",
        "description": "Run HippoRAG 2 Personalized PageRank over CC Shop's 2,400+ edge musical signal-chain knowledge graph for a product ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer", "description": "CC Shop numeric product ID (e.g. 84782 for Neumann U 87 Ai)"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 6, "default": 4},
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "build_signal_chain_rig",
        "description": "Assemble a budget-constrained multi-slot compatible musical rig from live in-stock catalog items.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene": {
                    "type": "string",
                    "enum": ["bedroom_vocal", "stage_guitar", "quiet_practice", "chinese_folk", "live_band_pa", "electronic_dj"],
                    "default": "bedroom_vocal",
                },
                "budget_yuan": {"type": "integer", "minimum": 2500, "maximum": 100000, "default": 8000},
            },
        },
    },
    {
        "name": "list_certified_stores",
        "description": "List CC Shop's 6 certified specialty music partner stores with showroom addresses, hours, and Amap coordinates.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

MCP_RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "ccshop://catalog/summary",
        "name": "CC Shop Catalog & Knowledge Coverage Summary",
        "mimeType": "application/json",
        "annotations": {"cacheScope": "public", "ttlMs": 300000},
    },
    {
        "uri": "ccshop://kg/stats",
        "name": "HippoRAG 2 Musical Signal-Chain Knowledge Graph Stats",
        "mimeType": "application/json",
        "annotations": {"cacheScope": "public", "ttlMs": 600000},
    },
    {
        "uri": "ccshop://policy/returns",
        "name": "CC Shop Active Instrument Return & Trial Policy Clauses",
        "mimeType": "application/json",
        "annotations": {"cacheScope": "public", "ttlMs": 3600000},
    },
    {
        "uri": "ccshop://stores/directory",
        "name": "Certified Partner Music Showrooms Directory",
        "mimeType": "application/json",
        "annotations": {"cacheScope": "public", "ttlMs": 3600000},
    },
]

MCP_PROMPTS: list[dict[str, Any]] = [
    {
        "name": "design_instrument_rig",
        "description": "Skill prompt for assembling a complete budget-grounded musical signal chain using CC Shop tools.",
        "arguments": [
            {"name": "scene", "description": "Musical scene (e.g. bedroom_vocal, stage_guitar, quiet_practice)", "required": True},
            {"name": "budget_yuan", "description": "Maximum total budget in CNY", "required": True},
        ],
    },
    {
        "name": "verify_signal_chain_compatibility",
        "description": "Skill prompt for checking electrical/acoustic gear compatibility via HippoRAG 2 before checkout.",
        "arguments": [
            {"name": "product_id", "description": "Target instrument product ID", "required": True},
        ],
    },
]


def _origin() -> str:
    return (os.getenv("PUBLIC_ORIGIN") or "https://aftercare.ccatelier.top").rstrip("/")


def _rpc_ok(req_id: Any, result: dict[str, Any], method: str) -> JSONResponse:
    return JSONResponse(
        {"jsonrpc": "2.0", "id": req_id, "result": result},
        headers={
            "Mcp-Protocol-Version": MCP_PROTOCOL_VERSION,
            "Mcp-Method": method,
        },
    )


def _rpc_err(req_id: Any, code: int, message: str, method: str = "error") -> JSONResponse:
    return JSONResponse(
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}},
        headers={
            "Mcp-Protocol-Version": MCP_PROTOCOL_VERSION,
            "Mcp-Method": method,
        },
    )


def handle_mcp_rpc(payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Pure JSON-RPC 2.0 dispatcher (offline unit-testable for initialize/list/prompts)."""
    method = str(payload.get("method") or "")
    params = payload.get("params") or {}

    if method == "initialize":
        return (
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": "cc-shop-mcp", "version": "2026.12"},
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "stateless": True,
            },
            method,
        )

    if method == "tools/list":
        return {"tools": MCP_TOOLS}, method

    if method == "resources/list":
        return {"resources": MCP_RESOURCES}, method

    if method == "prompts/list":
        return {"prompts": MCP_PROMPTS}, method

    if method == "prompts/get":
        pname = str(params.get("name") or "")
        args = params.get("arguments") or {}
        if pname == "design_instrument_rig":
            scene = str(args.get("scene") or "bedroom_vocal")
            budget = str(args.get("budget_yuan") or "8000")
            return (
                {
                    "description": "Budget-constrained CC Shop signal-chain rig builder workflow",
                    "messages": [
                        {
                            "role": "user",
                            "content": {
                                "type": "text",
                                "text": (
                                    f"Call `build_signal_chain_rig(scene='{scene}', budget_yuan={budget})`, verify total stays "
                                    "strictly within budget, and validate accessory compatibility via `gear_compatibility_graph`."
                                ),
                            },
                        }
                    ],
                },
                method,
            )
        if pname == "verify_signal_chain_compatibility":
            pid = str(args.get("product_id") or "84782")
            return (
                {
                    "description": "HippoRAG 2 compatibility audit workflow",
                    "messages": [
                        {
                            "role": "user",
                            "content": {
                                "type": "text",
                                "text": (
                                    f"Call `gear_compatibility_graph(product_id={pid})` and explain required phantom power, "
                                    "impedance, amplification, and acoustic accessories strictly from returned graph edges."
                                ),
                            },
                        }
                    ],
                },
                method,
            )
        raise KeyError(f"Unknown prompt: {pname}")

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        if uri == "ccshop://catalog/summary":
            with db() as c:
                prods = int(c.execute("SELECT COUNT(*) AS n FROM product_embedding").fetchone()["n"] or 0)
                imgs = int(c.execute("SELECT COUNT(DISTINCT product_id) AS n FROM product_image").fetchone()["n"] or 0)
                revs = int(c.execute("SELECT COUNT(*) AS n FROM product_review").fetchone()["n"] or 0)
            body = {"products": prods, "imaged_products": imgs, "verified_reviews": revs, "currency": "CNY"}
        elif uri == "ccshop://kg/stats":
            body = gear_kg.kg_stats()
        elif uri == "ccshop://policy/returns":
            clauses = policy.search("mall", "退货 7天 试音 包装 运费")[:6]
            body = {"clauses": clauses}
        elif uri == "ccshop://stores/directory":
            with db() as c:
                rows = c.execute(
                    """SELECT name, pickup_city, pickup_address, pickup_hours
                       FROM merchant_store WHERE shop='mall' AND status='APPROVED' ORDER BY created ASC"""
                ).fetchall()
            body = {"stores": [dict(r) for r in rows]}
        else:
            raise KeyError(f"Unknown resource URI: {uri}")
        return (
            {
                "contents": [
                    {"uri": uri, "mimeType": "application/json", "text": json.dumps(body, ensure_ascii=False)}
                ]
            },
            method,
        )

    if method == "tools/call":
        tname = str(params.get("name") or "")
        args = params.get("arguments") or {}
        if tname == "search_instruments":
            q = str(args.get("query") or "").strip()
            if not q:
                raise ValueError("query is required")
            lim = max(1, min(12, int(args.get("limit") or 5)))
            max_p = int(args["max_price_yuan"]) * 100 if args.get("max_price_yuan") else None
            res = semantic_catalog.hybrid_product_search(
                q,
                limit=lim,
                category=str(args.get("category") or ""),
                max_price_cents=max_p,
            )
            data = {"query": q, "items": res.get("items") or []}
        elif tname == "gear_compatibility_graph":
            pid = int(args.get("product_id") or 0)
            if pid <= 0:
                raise ValueError("valid product_id is required")
            lim = max(1, min(6, int(args.get("limit") or 4)))
            data = gear_kg.get_product_kg_recommendations(pid, companion_limit=lim)
        elif tname == "build_signal_chain_rig":
            scene = str(args.get("scene") or "bedroom_vocal")
            budget = max(2500, min(100000, int(args.get("budget_yuan") or 8000)))
            data = rig_architect.build_grounded_rig(scene=scene, budget_yuan=budget)
        elif tname == "list_certified_stores":
            with db() as c:
                rows = c.execute(
                    """SELECT name, pickup_city, pickup_address, pickup_hours
                       FROM merchant_store WHERE shop='mall' AND status='APPROVED' ORDER BY created ASC"""
                ).fetchall()
            data = {"stores": [dict(r) for r in rows]}
        else:
            raise KeyError(f"Unknown tool: {tname}")
        return (
            {
                "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                "structuredContent": data,
                "isError": False,
            },
            method,
        )

    raise NotImplementedError(f"Unsupported MCP method: {method}")


@router.get("/.well-known/mcp.json")
def mcp_discovery_manifest() -> dict[str, Any]:
    """2026 Stateless Streamable HTTP MCP Discovery Manifest."""
    base = _origin()
    return {
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "transport": "streamable-http",
        "stateless": True,
        "endpoint": f"{base}/mcp",
        "serverInfo": {
            "name": "CC Shop Musical Instruments MCP Server",
            "version": "2026.12",
        },
        "capabilities": {
            "tools": len(MCP_TOOLS),
            "resources": len(MCP_RESOURCES),
            "prompts": len(MCP_PROMPTS),
        },
        "auth": "none_required_for_read_only_catalog_and_kg",
    }


@router.post("/mcp")
async def mcp_streamable_http(request: Request) -> JSONResponse:
    """Stateless Streamable HTTP JSON-RPC 2.0 MCP endpoint."""
    enforce_rate_limit(request, "mcp_public", 30)
    try:
        payload = await request.json()
    except (ValueError, TypeError):
        return _rpc_err(None, -32700, "Parse error")
    if not isinstance(payload, dict):
        return _rpc_err(None, -32600, "Invalid Request")
    req_id = payload.get("id")
    method = str(payload.get("method") or "")
    try:
        result, m = handle_mcp_rpc(payload)
        return _rpc_ok(req_id, result, m)
    except NotImplementedError as exc:
        return _rpc_err(req_id, -32601, str(exc), method)
    except (KeyError, ValueError) as exc:
        return _rpc_err(req_id, -32602, str(exc), method)
    except (OSError, RuntimeError, TypeError) as exc:
        return _rpc_err(req_id, -32603, f"Internal error: {exc}", method)
