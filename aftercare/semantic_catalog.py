"""Hybrid Semantic + Lexical RRF Product Search backed by pgvector 512d BGE ONNX embeddings."""

import asyncio
import logging
import time
from typing import Literal

from fastapi import APIRouter, Query

from .db import db
from .policy import terms as jieba_terms
from .policy import vector as bge_vector
from .product_images import cover_images
from .semantic_cache import SEARCH_CACHE
from .storefront import rating_summaries, sellers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/catalog", tags=["semantic-catalog"])

VIBE_ENRICHMENTS = [
    (("电子鼓", "静音", "耳机", "耳返", "入耳"), "适合宿舍深夜练习 不扰民 降噪 居家练琴"),
    (("民谣", "尤克里里", "古典"), "弹唱 指弹 温暖原声 木吉他 客厅演奏"),
    (("电吉他", "Les Paul", "Telecaster", "Strat", "ES-335", "音箱", "效果器"), "摇滚 蓝调 布鲁斯 爵士 独立音乐 乐队排练"),
    (("合成器", "MIDI", "键盘", "电钢", "钢琴"), "编曲 电子音乐 舞台演出 音乐制作 练琴考级"),
    (("话筒", "麦克风", "声卡", "监听音箱", "音频接口"), "居家录音 播客 人声翻唱 混音母带 录音棚"),
    (("小提琴", "大提琴", "萨克斯", "长笛", "小号", "单簧管"), "交响乐团 音乐学院 独奏考级 古典弦乐管乐"),
    (("爵士鼓", "军鼓", "镲片", "卡洪", "手碟"), "节奏律动 乐队现场 打击乐 疗愈空灵 鼓房排练"),
    (("DJ", "控制器"), "打碟 电子派对 混音台 现场控台"),
    (("古筝", "琵琶", "二胡", "敦煌", "虎丘", "朱雀"), "中国民乐 民族乐器 国风 艺考 古典演奏"),
    (("圆号", "长号", "小号", "短号", "单簧管", "长笛"), "交响乐团 铜管 木管 管乐团 考级"),
    (("曼陀林", "班卓", "竖琴"), "蓝草 乡村 凯尔特 原声民谣 独奏"),
    (("PA", "主扩", "有源", "无线手持", "领夹"), "现场演出 舞台扩声 Livehouse 会议主持 无线话筒"),
    (("手风琴", "Accordion", "Scandalli", "FR-4x"), "手风琴 键盘风箱 欧洲民谣 伴奏 考级独奏"),
    (("口琴", "Harmonica", "Super 64", "Sirius", "Marine Band", "Seydel"), "半音阶口琴 布鲁斯十孔口琴 便携随身吹奏 爵士独奏"),
    (("邦戈", "康加", "Bongo", "Conga", "LP Matador", "LP Aspire"), "拉丁打击乐 手鼓 邦戈 康加 乐队律动"),
    (("话放", "压缩器", "1073", "WA-2A", "WA76", "LA-610", "PURE DRIVE"), "录音棚 机架话放 电子管光电压缩 母带处理 模拟染色"),
    (("黑胶", "唱盘", "SL-1200", "PLX-1000", "AT-LP120"), "直驱黑胶唱盘 DJ 搓盘 采样转录 黑胶发烧"),
    (("低音提琴", "Double Bass", "SLB300", "VB305", "SB150"), "低音提琴 爵士拨弦 交响乐团 贝斯提琴"),
    (("笛子", "洞箫", "苦竹", "紫竹", "董雪华", "湛文兵"), "国风民乐 演奏竹笛 紫竹洞箫 艺考独奏"),
    (("肩背", "Keytar", "AX-Edge", "SHS-500", "Vortex"), "舞台肩背键盘 Keytar 现场主音 便携电子合成"),
    (("无线系统", "吉他无线", "GLXD16", "WL-50", "WL-20L", "Relay G10", "XSW-D"), "乐器无线收发 告别线缆 舞台自由走位 零延迟"),
    (("防反射", "吸音板", "声学罩", "Aston Halo", "RF-X", "Kaotica", "Primacoustic"), "居家卧室录音 声学吸音防反射 干声降噪 播客配音"),
    (("卡林巴", "拇指琴", "Kalimba", "Hluru", "Gecko"), "拇指琴 卡林巴 治愈便携 解压小乐器"),
    (("马林巴", "木琴", "颤音琴", "Marimba", "Vibraphone", "Adams"), "音乐会打击乐 马林巴 高音木琴 爵士颤音琴 艺考独奏"),
    (("调音台", "CQ-18T", "MG12XU", "X32", "BiG SiX", "Signature 12"), "现场演出调音台 多轨混音 乐队排练 直播声卡"),
    (("低音炮", "低音监听", "7050", "HS8S", "S10.4", "KH 750"), "录音棚低音炮 超低频监听 Sub-Bass 混音母带"),
    (("循环", "Looper", "RC-600", "RC-500", "RC-5", "Ditto"), "循环乐句工作站 Looper 一人乐队 街头弹唱 叠录"),
    (("节拍器", "Wittner", "SQ200", "TM-70T"), "机械节拍器 校音表 考级练琴 节奏训练"),
    (("航空硬箱", "碳纤维", "BAM", "GEWA", "SKB"), "碳纤维琴箱 航空托运硬箱 提琴吉他防撞保护"),
    (("贝斯尤克里里", "U-BASS", "M-Bass"), "便携电箱贝斯 尤克里里低音 旅行贝斯"),
    (("双簧管", "Oboe", "Lorée", "Marigaux", "YOB-"), "双簧管 交响木管 管弦乐团 独奏考级"),
    (("大管", "巴松", "Bassoon", "Renard", "Schreiber"), "巴松 大管 低音木管 交响乐团 独奏"),
    (("大号", "上低音号", "Tuba", "Miraphone", "YBB-", "EBB534", "YEP-"), "交响大号 低音铜管 管乐团 上低音号"),
    (("古琴", "伏羲式", "仲尼式", "蕉叶式", "钧天坊", "虞山"), "传统古琴 伏羲仲尼 七弦琴 国风生漆收藏"),
    (("工作台", "工作桌", "音箱脚架", "Zaor", "Output Platform"), "编曲工作桌 录音棚家具 88键托盘 机架工作台"),
]


def build_product_text_doc(p: dict, review_snippet: str = "") -> str:
    name = (p.get("name") or "").strip()
    brand = (p.get("brand_name") or "").strip()
    cat = (p.get("product_category_name") or "").strip()
    sub = (p.get("sub_title") or "").strip()
    vibes = [v for keys, v in VIBE_ENRICHMENTS if any(k.lower() in name.lower() for k in keys)]
    parts = [brand, name, cat, sub, " ".join(vibes), review_snippet]
    return " ".join(x for x in parts if x).strip()


def hybrid_product_search(
    query: str,
    *,
    limit: int = 8,
    category: str = "",
    max_price_cents: int | None = None,
) -> dict:
    """Fuse pgvector cosine similarity + Jieba lexical overlap via Reciprocal Rank Fusion (k=60)."""
    _t0 = time.perf_counter()
    _cache_key = f"{(query or '').strip().lower()}|{limit}|{category}|{max_price_cents}"
    _cached = SEARCH_CACHE.get(_cache_key)
    if _cached is not None:
        return _cached

    q = (query or "").strip()
    if not q:
        return {"query": "", "mode": "hybrid_rrf", "items": []}

    q_vec = bge_vector(q)
    q_terms = jieba_terms(q)
    where = ["1=1"]
    params: list = []
    if category and category != "全部":
        where.append("category = %s")
        params.append(category)
    if max_price_cents is not None:
        where.append("price_cents <= %s")
        params.append(max_price_cents)
    where_sql = " AND ".join(where)

    with db() as c:
        vec_rows = c.execute(
            f"""SELECT product_id, title, brand, category, price_cents,
                       1 - (embedding <=> %s::vector) AS sim
                FROM product_embedding
                WHERE {where_sql}
                ORDER BY embedding <=> %s::vector ASC
                LIMIT 36""",
            [q_vec, *params, q_vec],
        ).fetchall()

        lex_rows = []
        if q_terms:
            lex_rows = c.execute(
                f"""SELECT product_id, title, brand, category, price_cents,
                           cardinality(ARRAY(SELECT unnest(tokens) INTERSECT SELECT unnest(%s::text[]))) AS hits
                    FROM product_embedding
                    WHERE {where_sql} AND (tokens && %s::text[] OR title ILIKE %s OR text_doc ILIKE %s)
                    ORDER BY hits DESC, price_cents ASC
                    LIMIT 36""",
                [q_terms, *params, q_terms, f"%{q}%", f"%{q}%"],
            ).fetchall()

    meta: dict[int, dict] = {}
    vec_rank: dict[int, tuple[int, float]] = {}
    for rank, r in enumerate(vec_rows, start=1):
        pid = int(r["product_id"])
        meta[pid] = r
        vec_rank[pid] = (rank, float(r["sim"] or 0.0))

    lex_rank: dict[int, tuple[int, int]] = {}
    for rank, r in enumerate(lex_rows, start=1):
        pid = int(r["product_id"])
        meta.setdefault(pid, r)
        lex_rank[pid] = (rank, int(r["hits"] or 0))

    fused = []
    for pid, r in meta.items():
        vr, sim = vec_rank.get(pid, (80, 0.0))
        lr, hits = lex_rank.get(pid, (80, 0))
        rrf = (1.0 / (60.0 + vr)) + (1.0 / (60.0 + lr))
        fused.append((rrf, sim, hits, pid, r))

    fused.sort(key=lambda x: x[0], reverse=True)
    top = fused[:limit]
    pids = [x[3] for x in top]
    if not pids:
        return {"query": q, "mode": "hybrid_rrf", "items": []}

    imgs = cover_images(pids)
    ratings = rating_summaries(pids)
    merchants = sellers(pids)

    items = []
    for rrf, sim, hits, pid, r in top:
        rt = ratings.get(pid)
        items.append(
            {
                "id": pid,
                "name": r["title"],
                "brand": r["brand"] or "CC Shop",
                "category": r["category"],
                "price_cents": int(r["price_cents"] or 0),
                "image_url": imgs.get(pid),
                "rating_avg": rt["rating_avg"] if rt else None,
                "review_count": rt["review_count"] if rt else 0,
                "seller": merchants.get(pid),
                "semantic_score": round(sim, 3),
                "rrf_score": round(rrf, 5),
                "lexical_hits": hits,
            }
        )
    _out = {"query": q, "mode": "hybrid_rrf", "terms": q_terms[:8], "items": items}
    SEARCH_CACHE.put(_cache_key, _out, ttl_seconds=120.0, compute_ms=(time.perf_counter() - _t0) * 1000)
    return _out




def neural_rerank_items(query: str, items: list[dict], *, top_n: int) -> tuple[list[dict], bool]:
    """Optional SiliconFlow BAAI/bge-reranker-v2-m3 Cross-Encoder reranking with instant RRF fallback."""
    import json as _json
    import os as _os
    import urllib.request as _req

    api_key = (_os.getenv("LLM_API_KEY") or "").strip()
    if not api_key or len(items) <= 2:
        return items[:top_n], False
    docs = [f"{it.get('brand', '')} {it.get('name', '')} ({it.get('category', '')})" for it in items[:20]]
    payload = _json.dumps(
        {
            "model": "BAAI/bge-reranker-v2-m3",
            "query": query,
            "documents": docs,
            "top_n": min(top_n, len(docs)),
            "return_documents": False,
        }
    ).encode()
    try:
        r = _req.Request(
            "https://api.siliconflow.cn/v1/rerank",
            data=payload,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with _req.urlopen(r, timeout=2.8) as resp:
            data = _json.loads(resp.read().decode())
        results = data.get("results") or []
        if not results:
            return items[:top_n], False
        reranked = []
        for entry in results:
            idx = int(entry.get("index", -1))
            if 0 <= idx < len(items):
                it = dict(items[idx])
                it["rerank_score"] = round(float(entry.get("relevance_score", 0.0)), 4)
                reranked.append(it)
        return (reranked[:top_n], True) if reranked else (items[:top_n], False)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        return items[:top_n], False


@router.get("/semantic-search")
async def semantic_search(
    q: str = Query(min_length=1, max_length=120),
    category: Literal[
        "",
        "全部",
        "吉他与贝斯",
        "键盘与合成器",
        "管弦与打击乐",
        "音频与效果器",
        "琴弦与配件",
    ] = "",
    max_price: int | None = Query(default=None, ge=0, le=100000000),
    limit: int = Query(default=8, ge=1, le=24),
    rerank: bool = Query(default=False),
):
    def _run():
        fetch_n = max(limit, 16) if rerank else limit
        res = hybrid_product_search(
            q,
            limit=fetch_n,
            category=category,
            max_price_cents=max_price,
        )
        if rerank and res.get("items"):
            top_items, used = neural_rerank_items(q, res["items"], top_n=limit)
            res["items"] = top_items
            res["mode"] = "hybrid_rrf+bge_reranker_v2_m3" if used else "hybrid_rrf"
        return res

    return await asyncio.to_thread(_run)
