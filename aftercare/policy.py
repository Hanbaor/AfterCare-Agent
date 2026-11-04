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


def ingest():
    docs = json.loads((ROOT / "data/policies/clauses.json").read_text())
    with db() as c:
        for shop, rule in RULES.items():
            for d in docs:
                body = d["body"].format(days=rule["days"])
                text = d["title"] + " " + body
                c.execute(
                    """INSERT INTO policy VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)
                    ON CONFLICT (shop,version,clause) DO UPDATE SET body=EXCLUDED.body,title=EXCLUDED.title,terms=EXCLUDED.terms,embedding=EXCLUDED.embedding,category=EXCLUDED.category,since=EXCLUDED.since,until_date=EXCLUDED.until_date""",
                    (
                        shop,
                        rule["version"],
                        d["clause"],
                        d["category"],
                        d["doc"],
                        d["title"],
                        body,
                        d["since"],
                        d["until"],
                        terms(text),
                        vector(text),
                    ),
                )
    return len(docs) * len(RULES)


def search(shop, query, category="*"):
    criteria = "shop=%s AND version=%s AND category IN ('*',%s) AND CURRENT_DATE BETWEEN since AND until_date"
    args = (shop, RULES[shop]["version"], category)
    with db() as c:
        lexical = c.execute(
            "SELECT clause,cardinality(ARRAY(SELECT unnest(terms) INTERSECT SELECT unnest(%s::text[]))) n FROM policy WHERE "
            + criteria
            + " ORDER BY n DESC,clause LIMIT 8",
            (terms(query), *args),
        ).fetchall()
        semantic = c.execute(
            "SELECT doc,title,version,clause,category,body,shop FROM policy WHERE "
            + criteria
            + " ORDER BY embedding <=> %s::vector,clause LIMIT 8",
            (*args, vector("为这个句子生成表示以用于检索相关文章：" + query)),
        ).fetchall()
        if not semantic:
            raise BusinessError("INDEX_UNAVAILABLE", "适用的政策尚未入库")
        ranks = {}
        for hits in ([r for r in lexical if r["n"]], semantic):
            for rank, r in enumerate(hits, 1):
                ranks[r["clause"]] = ranks.get(r["clause"], 0) + 1 / (60 + rank)
        ids = sorted(ranks, key=ranks.get, reverse=True)[:3]
        return [
            c.execute(
                "SELECT doc,title,version,clause,category,body,shop FROM policy WHERE "
                + criteria
                + " AND clause=%s",
                (*args, i),
            ).fetchone()
            for i in ids
        ]
