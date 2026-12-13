import hashlib
import json
from functools import lru_cache

import jieba
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .config import ROOT
from .contracts import BusinessError
from .db import db

RULES = json.loads((ROOT / "data/policies/rules.json").read_text())
REVISION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"


@lru_cache(maxsize=1)
def encoder():
    files = ROOT / ".cache/bge"
    for name, expected in [
        (
            "tokenizer.json",
            "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
        ),
        (
            "model_quantized.onnx",
            "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
        ),
    ]:
        if (
            not (files / name).exists()
            or hashlib.sha256((files / name).read_bytes()).hexdigest() != expected
        ):
            raise BusinessError("INDEX_UNAVAILABLE", "缺少已锁定的 BGE 模型文件")
    tokenizer = Tokenizer.from_file(str(files / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return tokenizer, ort.InferenceSession(
        str(files / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"]
    )


def vector(text):
    tokenizer, model = encoder()
    e = tokenizer.encode(text)
    inputs = {
        k: np.asarray([v], dtype=np.int64)
        for k, v in [
            ("input_ids", e.ids),
            ("attention_mask", e.attention_mask),
            ("token_type_ids", e.type_ids),
        ]
    }
    v = model.run(None, inputs)[0][0, 0]
    return json.dumps((v / np.linalg.norm(v)).tolist())


def terms(text):
    return sorted(
        {w.strip() for w in jieba.cut_for_search(text) if w.strip() and w.isalnum()}
    )


def today():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Shanghai")).date()


def context(shop, quote=None):
    """Only trusted merchant facts or server configuration choose policy scope."""
    rule = RULES[shop]
    if quote is None:
        return {"version": rule["version"], "category": None, "as_of": today()}
    if quote.policy_date is None or quote.return_window_days is None:
        raise BusinessError(
            "POLICY_CONTEXT_UNAVAILABLE",
            "商城没有返回可核实的政策适用日期与规则，请稍后核对",
        )
    if (
        quote.rule_version != rule["version"]
        or quote.return_window_days != rule["days"]
    ):
        raise BusinessError(
            "PROPOSAL_STALE", "商城资格规则与当前政策不一致，需要重新核对规则"
        )
    return {
        "version": quote.rule_version,
        "category": quote.policy_category,
        "as_of": quote.policy_date,
    }


def content_hash(row):
    keys = (
        "shop",
        "version",
        "clause",
        "category",
        "doc",
        "title",
        "body",
        "effective_from",
        "effective_to",
    )
    return hashlib.sha256(
        json.dumps(
            {k: row[k] for k in keys}, ensure_ascii=False, sort_keys=True, default=str
        ).encode()
    ).hexdigest()


def source(row):
    out = {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in row.items()}
    out["content_hash"] = content_hash(out)
    return out


COLUMNS = "shop,version,clause,category,doc,title,body,since effective_from,until_date effective_to"


def ingest(*, reindex=False):
    from datetime import date

    docs = json.loads((ROOT / "data/policies/clauses.json").read_text())
    ids = set()
    prepared = []
    for d in docs:
        if (
            set(d) != {"doc", "clause", "title", "body", "category", "since", "until"}
            or d["clause"] in ids
        ):
            raise BusinessError("POLICY_INVALID", "政策字段缺失、额外字段或条款重复")
        ids.add(d["clause"])
        if d["category"] not in {"*", "digital", "daily", "home"} or date.fromisoformat(
            d["since"]
        ) > date.fromisoformat(d["until"]):
            raise BusinessError("POLICY_INVALID", "政策品类或有效期不合法")
        for shop, rule in RULES.items():
            body = d["body"].format(days=rule["days"])
            r = {
                "shop": shop,
                "version": rule["version"],
                "clause": d["clause"],
                "category": d["category"],
                "doc": d["doc"],
                "title": d["title"],
                "body": body,
                "effective_from": d["since"],
                "effective_to": d["until"],
            }
            prepared.append(r)
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended('policy-ingest',0))")
        unchanged = set()
        for r in prepared:
            old = c.execute(
                "SELECT "
                + COLUMNS
                + " FROM policy WHERE shop=%s AND version=%s AND clause=%s",
                (r["shop"], r["version"], r["clause"]),
            ).fetchone()
            if old and content_hash(old) != content_hash(r):
                raise BusinessError(
                    "POLICY_VERSION_CONFLICT",
                    "已发布条款内容变化，必须发布新版本，不允许覆盖旧证据",
                )
            if old:
                unchanged.add((r["shop"], r["version"], r["clause"]))
        for r in prepared:
            if not reindex and (r["shop"], r["version"], r["clause"]) in unchanged:
                continue
            text = r["title"] + " " + r["body"]
            c.execute(
                """INSERT INTO policy(shop,version,clause,category,doc,title,body,since,until_date,terms,embedding)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)
                ON CONFLICT(shop,version,clause) DO UPDATE SET terms=EXCLUDED.terms,embedding=EXCLUDED.embedding""",
                (
                    r["shop"],
                    r["version"],
                    r["clause"],
                    r["category"],
                    r["doc"],
                    r["title"],
                    r["body"],
                    r["effective_from"],
                    r["effective_to"],
                    terms(text),
                    vector(text),
                ),
            )
    return len(prepared)


def required_clauses(shop, category):
    rule = RULES[shop]
    return rule.get("required_clauses", []) + rule.get("category_clauses", {}).get(
        category, []
    )


def search(
    shop, query, category=None, *, version=None, as_of=None, include_required=False
):
    """Category/date arguments are internal trusted context, never MCP parameters."""
    version = version or RULES[shop]["version"]
    as_of = as_of or today()
    criteria = "shop=%s AND version=%s AND (category='*' OR category=%s) AND %s::date BETWEEN since AND until_date"
    args = (shop, version, category, as_of)
    embedding = vector("为这个句子生成表示以用于检索相关文章：" + query)
    with db() as c:
        # Both recall lanes and final evidence see the same policy publication snapshot.
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if not c.execute(
            "SELECT 1 FROM policy WHERE shop=%s AND version=%s LIMIT 1", (shop, version)
        ).fetchone():
            raise BusinessError("INDEX_UNAVAILABLE", "当前规则版本的政策尚未入库")
        lexical = c.execute(
            "SELECT clause,cardinality(ARRAY(SELECT unnest(terms) INTERSECT SELECT unnest(%s::text[]))) n FROM policy WHERE "
            + criteria
            + " ORDER BY n DESC,clause LIMIT 8",
            (terms(query), *args),
        ).fetchall()
        semantic = c.execute(
            "SELECT clause FROM policy WHERE "
            + criteria
            + " ORDER BY embedding <=> %s::vector,clause LIMIT 8",
            (*args, embedding),
        ).fetchall()
        if not semantic:
            raise BusinessError(
                "POLICY_EVIDENCE_MISSING",
                "当前商店、品类和日期没有适用政策，不能据此生成退货方案",
            )
        ranks = {}
        for hits in ([r for r in lexical if r["n"]], semantic):
            for rank, r in enumerate(hits, 1):
                ranks[r["clause"]] = ranks.get(r["clause"], 0) + 1 / (60 + rank)
        ids = sorted(ranks, key=lambda key: (-ranks[key], key))[:3]
        if include_required:
            ids = list(dict.fromkeys(ids + required_clauses(shop, category)))

        results = []
        for clause in ids:
            row = c.execute(
                "SELECT "
                + COLUMNS
                + " FROM policy WHERE "
                + criteria
                + " AND clause=%s",
                (*args, clause),
            ).fetchone()
            if row is None:
                raise BusinessError(
                    "POLICY_EVIDENCE_MISSING",
                    "必要政策条款缺失或不适用，暂不能生成方案",
                )
            r = source(row)
            r["applicability"] = {
                "category": category,
                "date": str(as_of),
                "basis": "merchant" if category else "general_or_unknown_category",
            }
            results.append(r)
        return results


def search_explained(
    shop, query, category=None, *, version=None, as_of=None, limit=5
):
    """Run the same hybrid lexical + BGE ONNX vector RRF pipeline with full score breakdown."""
    import time

    started = time.monotonic()
    clean_query = (query or "").strip()
    if not clean_query:
        raise BusinessError("QUERY_REQUIRED", "请输入要检索的售后政策关键词或问题")
    if shop not in RULES:
        raise BusinessError("INVALID_SHOP", "未知商店")
    include_all = category == "all"
    if category in ("", "all", "*"):
        category = None
    version = version or RULES[shop]["version"]
    as_of = as_of or today()
    if include_all:
        criteria = "shop=%s AND version=%s AND %s::date BETWEEN since AND until_date"
        args = (shop, version, as_of)
    else:
        criteria = (
            "shop=%s AND version=%s AND (category='*' OR category=%s) "
            "AND %s::date BETWEEN since AND until_date"
        )
        args = (shop, version, category, as_of)
    query_terms = terms(clean_query)
    embedding = vector("为这个句子生成表示以用于检索相关文章：" + clean_query)
    with db() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if not c.execute(
            "SELECT 1 FROM policy WHERE shop=%s AND version=%s LIMIT 1",
            (shop, version),
        ).fetchone():
            raise BusinessError("INDEX_UNAVAILABLE", "当前规则版本的政策尚未入库")
        lexical_rows = c.execute(
            "SELECT clause, ARRAY(SELECT unnest(terms) INTERSECT SELECT unnest(%s::text[])) AS matched "
            "FROM policy WHERE "
            + criteria
            + " ORDER BY cardinality(ARRAY(SELECT unnest(terms) INTERSECT SELECT unnest(%s::text[]))) DESC, clause LIMIT 8",
            (query_terms, *args, query_terms),
        ).fetchall()
        semantic_rows = c.execute(
            "SELECT clause, (1 - (embedding <=> %s::vector))::float AS similarity "
            "FROM policy WHERE "
            + criteria
            + " ORDER BY embedding <=> %s::vector, clause LIMIT 8",
            (embedding, *args, embedding),
        ).fetchall()
        lexical_info = {}
        for rank, row in enumerate([r for r in lexical_rows if r["matched"]], 1):
            lexical_info[row["clause"]] = {
                "rank": rank,
                "hits": len(row["matched"]),
                "matched_terms": list(row["matched"]),
            }
        semantic_info = {}
        for rank, row in enumerate(semantic_rows, 1):
            semantic_info[row["clause"]] = {
                "rank": rank,
                "similarity": round(float(row["similarity"]), 4),
            }
        rrf_scores = {}
        for clause, info in lexical_info.items():
            rrf_scores[clause] = rrf_scores.get(clause, 0.0) + 1.0 / (60 + info["rank"])
        for clause, info in semantic_info.items():
            rrf_scores[clause] = rrf_scores.get(clause, 0.0) + 1.0 / (60 + info["rank"])
        ordered = sorted(rrf_scores, key=lambda key: (-rrf_scores[key], key))[:limit]
        items = []
        for idx, clause in enumerate(ordered, 1):
            row = c.execute(
                "SELECT " + COLUMNS + " FROM policy WHERE " + criteria + " AND clause=%s",
                (*args, clause),
            ).fetchone()
            if row is None:
                continue
            item = source(row)
            lex = lexical_info.get(clause)
            sem = semantic_info.get(clause)
            item["retrieval"] = {
                "final_rank": idx,
                "rrf_score": round(rrf_scores[clause], 5),
                "lexical_rank": lex["rank"] if lex else None,
                "lexical_hits": lex["hits"] if lex else 0,
                "matched_terms": lex["matched_terms"] if lex else [],
                "vector_rank": sem["rank"] if sem else None,
                "vector_similarity": sem["similarity"] if sem else None,
            }
            items.append(item)
    return {
        "query": clean_query,
        "shop": shop,
        "version": version,
        "category": category or "*",
        "as_of": str(as_of),
        "query_terms": query_terms,
        "model": "Xenova/bge-small-zh-v1.5 (ONNX INT8 · 512d)",
        "fusion": "RRF k=60 (Lexical ∩ Jieba + Cosine Vector)",
        "elapsed_ms": round((time.monotonic() - started) * 1000, 1),
        "items": items,
    }


def validate_sources(shop, proposal, quote):
    """Recheck an approved proposal before first submission, not before result replay."""
    scope = context(shop, quote)
    if proposal.get("policy_category") != quote.policy_category:
        raise BusinessError("PROPOSAL_STALE", "商品品类已变化，需要重新核对政策并确认")
    evidence = proposal.get("sources") or []
    if not set(required_clauses(shop, scope["category"])).issubset(
        {r.get("clause") for r in evidence}
    ):
        raise BusinessError(
            "PROPOSAL_STALE", "原方案缺少当前必要政策，需要重新生成并确认"
        )
    if not evidence:
        raise BusinessError("POLICY_EVIDENCE_MISSING", "原方案没有可核验的政策证据")
    with db() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for original in evidence:
            row = c.execute(
                "SELECT "
                + COLUMNS
                + " FROM policy WHERE shop=%s AND version=%s AND clause=%s AND (category='*' OR category=%s) AND %s::date BETWEEN since AND until_date",
                (
                    shop,
                    scope["version"],
                    original.get("clause"),
                    scope["category"],
                    scope["as_of"],
                ),
            ).fetchone()
            if (
                not row
                or not original.get("content_hash")
                or source(row)["content_hash"] != original["content_hash"]
            ):
                raise BusinessError(
                    "PROPOSAL_STALE",
                    "政策版本、内容或有效期已变化，需要重新生成方案并确认",
                )
