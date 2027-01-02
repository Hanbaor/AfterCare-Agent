"""Conditional LangGraph orchestration loop for the AfterCare assistant.

All merchant reads and writes execute through the authenticated MCP service; no
local tool implementation is visible to the host graph. Responsibilities are
split across focused companion modules:

- ``agent_llm``: provider HTTP client, PostgreSQL budget ledger, rate-limit gate
- ``agent_grounding``: evidence compaction and authoritative reply rendering
- ``agent_context``: deterministic entry gates, item resolution, action resume
- ``agent_loop``: model decision loop, tool write guards, grounding repair
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypedDict

import httpx
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph

from . import agent_context as _context
from . import agent_llm as _llm
from . import agent_loop as _loop
from . import speculative_router
from .agent_grounding import compact_evidence, grounded_reply
from .agent_llm import (
    SYSTEM,
    ModelContextLimit,
    ModelRateLimited,
    model_task,
    provider_delay,
    system_context,
)
from .client import client
from .config import dsn
from .conversation import product_reply
from .db import db, emit, scope

__all__ = [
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
]

LOGGED_TOOL_ARGS = {
    "keyword",
    "page",
    "since",
    "until",
    "order_ref",
    "order_item_ref",
    "action_ref",
    "application_ref",
    "category",
    "ticket_ref",
    "product_id",
    "product_ids",
    "quantity",
    "max_price_cents",
    "variant_hint",
    "command_ref",
    "limit",
    "status",
    "kind",
    "cursor",
    "origin_address",
    "store_name",
    "mode",
    "destination_address",
}


class State(TypedDict, total=False):
    service_choices: list
    service_selected: dict | None
    tracking_choices: list
    tracking_selected: dict | None
    cart_pending: dict
    job_id: str
    messages: list
    tools_used: int
    decisions: int
    resume_ref: str
    observed: dict
    evidence: dict
    goal: str
    reply: str
    calls: list
    item_handled: bool
    topic: str
    shopping: dict
    selection_released: bool
    active_products: list
    focused_product: dict | None
    expanded_searches: list
    grounding_repairs: int
    needs_grounding: bool
    product_question: dict
    owner: str


async def completion(messages, tools):
    """Call the configured LLM provider using the module's ``db`` and ``httpx`` hooks."""
    return await _llm.completion(messages, tools, db_fn=db, http_client=httpx)


@dataclass
class RunContext:
    """Per-invocation dependencies shared cleanly across LangGraph nodes."""

    job: dict
    scope: Any
    chat: Any
    variant: str
    selected: Any
    product_hint: dict
    approved_ref: str | None
    schemas: list
    start: float
    sdk: Any
    completion_fn: Callable[[list, list | None], Any]
    db_fn: Callable[[], Any]

    def emit(self, kind, body):
        with self.db_fn() as c:
            emit(c, self.scope, kind, body, self.chat)

    async def completion(self, messages, tools):
        return await self.completion_fn(messages, tools)

    async def read_tool(self, name, args, *, camel_checked=False):
        if not camel_checked:
            from . import camel_security

            camel_security.check_tool_capability(
                name,
                args if isinstance(args, dict) else {},
                owner=str(getattr(self.scope, "owner", "") or ""),
                record=True,
            )
        started = time.monotonic()
        r = await self.sdk.call_tool(name, args)
        result = r.structured_content or {"ok": False}
        self.emit(
            "tool",
            {
                "name": name,
                "job_id": str(self.job["id"]),
                "arguments": {k: v for k, v in args.items() if k in LOGGED_TOOL_ARGS},
                "ms": round((time.monotonic() - started) * 1000),
                "result": result,
            },
        )
        return result

    async def escalate(self, question):
        return await self.read_tool(
            "create_handoff", {"case_ref": str(self.chat), "issue": question[:300]}
        )

    async def reliable_read(self, name, args):
        result = await self.read_tool(name, args)
        if (result.get("error") or {}).get("retryable"):
            result = await self.read_tool(name, args)
            return result, 2
        return result, 1


def build_graph(ctx: RunContext) -> StateGraph:
    """Wire the seven-node conditional LangGraph state machine."""

    async def context_gate(st):
        return await _context.context_gate(ctx, st)

    async def load_product_context(st):
        return await _context.load_product_context(ctx, st)

    async def decide(st):
        return await _loop.decide(ctx, st)

    async def execute(st):
        return await _loop.execute(ctx, st)

    async def resume_action(st):
        return await _context.resume_action(ctx, st)

    async def load_item(st):
        return await _context.load_item(ctx, st)

    async def handle_item(st):
        return await _context.handle_item(ctx, st)

    def route(st):
        return _loop.route(ctx, st)

    graph = StateGraph(State)
    graph.add_node("context_gate", context_gate)
    graph.add_node("product_context", load_product_context)
    graph.add_node("decision", decide)
    graph.add_node("tools", execute)
    graph.add_node("resume_action", resume_action)
    graph.add_node("load_item", load_item)
    graph.add_node("item_request", handle_item)
    graph.add_conditional_edges(
        "item_request",
        lambda st: END if st.get("item_handled") else "decision",
        ["decision", END],
    )
    graph.add_conditional_edges(
        "load_item",
        lambda st: (
            "item_request"
            if st["observed"]["check_return_eligibility"]["ok"]
            else END
        ),
        ["item_request", END],
    )
    graph.add_edge(START, "product_context" if ctx.product_hint else "context_gate")
    graph.add_conditional_edges(
        "product_context",
        lambda st: END if st.get("item_handled") else "context_gate",
        [END, "context_gate"],
    )
    graph.add_conditional_edges(
        "context_gate",
        lambda st: (
            END
            if st.get("item_handled")
            else (
                "resume_action"
                if st.get("resume_ref")
                else ("load_item" if ctx.selected else "decision")
            )
        ),
        [END, "resume_action", "load_item", "decision"],
    )
    graph.add_edge("resume_action", END)
    graph.add_conditional_edges("decision", route, ["tools", "decision", END])
    graph.add_conditional_edges(
        "tools",
        lambda st: END if st.get("item_handled") else "decision",
        ["decision", END],
    )
    return graph


def published(state, selected=None, owner=""):
    """Project final graph state to an authoritative customer-facing reply with Critic verification."""
    from .critic import verify_and_reflect

    observed = state.get("observed", {})
    model_reply = str(state.get("reply") or "").strip()
    if state.get("item_handled"):
        raw = model_reply
    else:
        catalog_result = observed.get("search_products")
        is_rich_consult = bool(
            model_reply
            and len(model_reply) >= 45
            and (
                len(observed) > 1
                or any(
                    k in str(state.get("goal") or "")
                    for k in ("配什么", "搭配", "线材", "48V", "幻象电源", "退货", "政策", "宿舍", "录人声", "对比", "怎么选")
                )
            )
        )
        if catalog_result and not is_rich_consult:
            raw = product_reply(catalog_result, state.get("shopping", {}))
        else:
            raw = grounded_reply(
                model_reply,
                observed,
                state.get("goal", "") if selected else "",
            )
    eff_owner = str(state.get("owner") or owner or "")
    verdict = verify_and_reflect(
        raw,
        user_query=state.get("goal", ""),
        evidence=observed,
        surface="buyer_chat",
        owner=eff_owner,
        record=bool(eff_owner),
    )
    return verdict.final_reply


def _extract_product_hint(job, variant):
    intent = job.get("customer_intent") or {}
    product_hint = intent if variant == "full" else {}
    if product_hint.get("kind") == "product_question":
        # This context is a public catalogue hint, never an owned order or authority to write.
        return {**job, "customer_intent": None}, product_hint
    if product_hint.get("kind") == "handoff_request" and product_hint.get("product_id"):
        return job, {
            "product_ids": [product_hint["product_id"]],
            "sku": product_hint.get("sku"),
        }
    return job, {}


def _load_history(snap, job, s, chat):
    # Retain only whole completed prior turns, never a truncated tool exchange.
    history = [
        m
        for m in snap.values.get("messages", [])
        if m.get("role") in ("user", "assistant")
        and not m.get("tool_calls")
        and m.get("content")
    ][-10:]
    with db() as c:
        events = c.execute(
            "SELECT kind,body FROM event WHERE chat=%s AND owner=%s AND shop=%s AND kind IN ('user','assistant') ORDER BY id DESC LIMIT 12",
            (chat, s.owner, s.shop),
        ).fetchall()
    if events:
        history = [
            {
                "role": "user" if e["kind"] == "user" else "assistant",
                "content": e["body"]["message"],
            }
            for e in reversed(events)
        ]
        if (
            history
            and history[-1]["role"] == "user"
            and history[-1]["content"]
            in (job["input"], "申请整项退货：" + job["input"])
        ):
            history.pop()
    return history


async def run(job, variant="full"):
    """Run one customer turn through the persistent LangGraph workflow."""
    _prefetch = asyncio.create_task(speculative_router.run_speculative_prefetch(str(job.get("input") or "")))
    _prefetch.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
    s = scope(job["owner"], job["shop"])
    chat = job["chat"]
    model_task.set(str(chat))
    start = time.monotonic()
    intent = job.get("customer_intent") or {}
    approved_ref = (
        intent["action_ref"] if intent.get("kind") == "approved_return_resume" else None
    )
    from .guardrails import check_and_record

    verdict = check_and_record(job.get("input") or "", surface="buyer_chat", owner=s.owner)
    if verdict.blocked:
        return published({"reply": verdict.reply, "status": "DONE", "owner": s.owner, "goal": job.get("input") or ""}, job.get("order_item_ref"), owner=s.owner)
    job, product_hint = _extract_product_hint(job, variant)
    async with (
        client(s.owner, s.shop, agent=True) as sdk,
        AsyncPostgresSaver.from_conn_string(dsn()) as saver,
    ):
        discovery = await sdk.list_tools()
        schemas = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in discovery.tools
        ]
        ctx = RunContext(
            job=job,
            scope=s,
            chat=chat,
            variant=variant,
            selected=job.get("order_item_ref") if variant == "full" else None,
            product_hint=product_hint,
            approved_ref=approved_ref,
            schemas=schemas,
            start=start,
            sdk=sdk,
            completion_fn=lambda msgs, tools: completion(msgs, tools),
            db_fn=lambda: db(),
        )
        compiled = build_graph(ctx).compile(checkpointer=saver)
        config = {"configurable": {"thread_id": str(chat)}}
        snap = await compiled.aget_state(config)
        if snap.values.get("selection_released"):
            ctx.selected = None
        history = _load_history(snap, job, s, chat)
        if snap.values.get("job_id") == str(job["id"]):
            if snap.next:
                out = await asyncio.wait_for(
                    compiled.ainvoke(None, config), timeout=180
                )
                return published(out, ctx.selected, owner=s.owner)
            return published(snap.values, ctx.selected, owner=s.owner)
        last_proposal = (
            snap.values.get("evidence", {})
            .get("prepare_return_application", {})
            .get("data")
            or {}
        )
        pending_ref = last_proposal.get("action_ref")
        initial = {
            "job_id": str(job["id"]),
            "owner": s.owner,
            "topic": snap.values.get("topic", "after_sales"),
            "service_choices": snap.values.get("service_choices", []),
            "service_selected": snap.values.get("service_selected"),
            "shopping": snap.values.get("shopping", {}),
            "selection_released": snap.values.get("selection_released", False),
            "active_products": snap.values.get("active_products"),
            "focused_product": snap.values.get("focused_product"),
            "product_question": snap.values.get("product_question", {}),
            "item_handled": False,
            "expanded_searches": [],
            "grounding_repairs": 0,
            "needs_grounding": False,
            "resume_ref": approved_ref
            or (
                pending_ref
                if not job.get("draft_reason_code")
                and pending_ref
                and pending_ref in job["input"]
                else ""
            ),
            "observed": {},
            "messages": [*history, {"role": "user", "content": job["input"]}],
            "goal": job["input"],
            "decisions": 0,
            "tools_used": 0,
            "calls": [],
            "evidence": snap.values.get("evidence", {}),
        }
        out = await asyncio.wait_for(compiled.ainvoke(initial, config), timeout=180)
        result = published(out, ctx.selected, owner=s.owner)
        try:
            from .memory import ingest_conversation_turn

            ingest_conversation_turn(
                s.owner,
                job.get("input") or "",
                result if isinstance(result, str) else str(result or ""),
                scope="buyer",
                chat_id=chat,
            )
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
            pass
        return result
