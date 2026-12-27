# CC Shop · 2026 Agentic Musical Instrument Marketplace & Cross-Platform App Architecture

Live Production URL: **https://aftercare.ccatelier.top**

## 1. 2026 SOTA Agentic Commerce Architecture (12/12 Verified Pillars — 100.0 / 100)

| # | Pillar | Module(s) | Key 2025–2026 Research Paradigm |
|---|---|---|---|
| 1 | Hybrid Semantic Product Search | `aftercare/semantic_catalog.py` | 512d local BGE ONNX + pgvector + Jieba RRF + optional `BAAI/bge-reranker-v2-m3` |
| 2 | CoALA + Anti-Poisoning & Unlearning | `aftercare/memory.py` | 3-Tier Bi-Temporal Memory, Memory Admission Control (HTTP 400 on poisoning), LongMemEval Natural-Language Unlearning |
| 3 | Runtime 0ms Input Guardrails | `aftercare/guardrails.py` | Deterministic prompt-injection, jailbreak, privilege-escalation & cross-tenant defense |
| 4 | AP2 Cryptographic Mandates | `aftercare/a2a.py` | HMAC-SHA256 signed buyer-merchant after-sales negotiation mandates |
| 5 | Live Grounded Catalog & Media | `scripts/expand_catalog_v*.py`, `scripts/backfill_12_accessories.py` | 608 real instruments, 608/608 (100%) studio WebPs & certified stores, 806 verified reviews |
| 6 | Plan-Verify-Reflect Critic | `aftercare/critic.py` | Pre-publication self-verification & automated repair ledger |
| 7 | HippoRAG 2 Signal-Chain Graph | `aftercare/gear_kg.py` | 2,467 compatibility edges, 829 nodes, 23 roles, Personalized PageRank ($\alpha=0.85$) |
| 8 | ACE Playbook & Sleep-Time Compute | `aftercare/ace_playbook.py` | Agentic Context Engineering + Letta offline signal reflection & operator voting |
| 9 | Open Commerce Protocols & Context Eng | `aftercare/ucp_protocol.py`, `aftercare/a2ui.py`, `aftercare/mcp_streamable.py`, `aftercare/context_engineering.py` | A2A v0.3 (`/.well-known/agent.json`), UCP v1.0 (`/.well-known/ucp`), AAIF 2026 Stateless Streamable HTTP MCP (`/mcp`), A2UI + MCP Elicitation, Observation Masking & KV Prefix-Cache Layering |
| 10 | CaMeL Information-Flow Control | `aftercare/camel_security.py` | Google DeepMind CaMeL provenance taint tracking & capability gate before sensitive writes |
| 11 | MAV 4-Aspect Parallel Verifiers | `aftercare/critic.py` | Multi-Agent Verification across policy honesty, budget grounding, 48V acoustic signal-chain checks, and security redaction |
| 12 | A-MEM Zettelkasten + PASTE & Tier-0 Cascade | `aftercare/memory.py`, `aftercare/speculative_router.py`, `aftercare/semantic_cache.py` | Bi-directional associative memory graph (Alembic 031), async speculative tool prefetch, 0-token Tier-0 cascade & 200x bounded semantic/KG cache |

## 2. Multimodal, Merchant & O2O Capabilities
- **Multimodal Visual Search (`POST /api/vision/visual-search`)**: `Qwen/Qwen3-VL-8B-Instruct` recognizes uploaded instrument photos -> retrieves 6 pgvector matches + 3 HippoRAG 2 companions.
- **ARAG 3-Stage Personalized Storefront (`GET /api/agent/arag-feed`)**: Fuses CoALA memory, HippoRAG 2 anchors, and NLI constraint ranking on `/`.
- **Merchant AI Ops Radar & Agentic Share-of-Search (ASoS)** (`GET /api/merchant/intelligence`): Tracks store Top-5 AI recommendation share across 6 buyer intents, low-stock alerts, buyer watch demand, and O2O trial bookings.
- **Event-Driven Proactive Notifications**: Merchant restock or price-drop automatically triggers subscribed buyers' notification bells.
- **OpenTelemetry Observability (`GET /api/ops/eval-otel`)**: Standardized `gen_ai.evaluation.result` OTLP JSON export.

## 3. Cross-Platform App Suite
- **PWA Standalone App (`apps/web/public/manifest.webmanifest` + `sw.js`)**: Instant iOS/Android install, app shortcuts, branded offline shell, safe-area insets.
- **Native Android & iOS (`apps/mobile/`)**: Capacitor 7 native projects (`android/` + `ios/`), deep links (`https://aftercare.ccatelier.top/*`), camera/mic permissions, native haptics, status bar, and share sheet.
- **Native Windows & macOS Desktop (`apps/desktop/`)**: Tauri 2 lightweight desktop wrapper.
