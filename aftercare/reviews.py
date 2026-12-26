"""Verified buyer product reviews and ratings for CC Shop instruments."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import auth
from .db import db
from .merchants import merchant_backend
from .time_format import utc_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/catalog")
SessionUser = Annotated[dict, Depends(auth.session)]


def _optional_session(request: Request):
    try:
        return auth.session(request)
    except HTTPException:
        return None


def _check_verified_purchase(owner: str, product_id: int) -> tuple[bool, str]:
    """Return (verified_purchase, variant_label) if customer has purchased product_id in mall."""
    try:
        with db() as conn:
            bind = conn.execute(
                "SELECT member FROM binding WHERE owner=%s AND shop='mall'", (owner,)
            ).fetchone()
        if not bind:
            return False, ""
        res = merchant_backend(
            "buyer",
            "buyer_purchased_product",
            {"member": int(bind["member"]), "product_id": product_id},
        )
        return bool(res.get("purchased")), str(res.get("variant_label") or "")
    except (HTTPException, OSError, RuntimeError, ValueError) as exc:
        logger.warning('verified purchase check failed: %s', exc)
        return False, ""


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=2, max_length=500)
    variant_label: str = Field(default="", max_length=120)


@router.get("/{product_id}/reviews")
def list_product_reviews(product_id: int, request: Request):
    if product_id <= 0:
        raise HTTPException(404, "商品不存在")
    user = _optional_session(request)
    with db() as conn:
        rows = conn.execute(
            """SELECT id, owner, rating, variant_label, comment, verified_purchase, created
               FROM product_review WHERE product_id=%s
               ORDER BY verified_purchase DESC, created DESC LIMIT 50""",
            (product_id,),
        ).fetchall()
    items = []
    my_review = None
    for r in rows:
        owner = r["owner"]
        masked = owner if len(owner) <= 3 else owner[:2] + "***" + owner[-1]
        entry = {
            "id": str(r["id"]),
            "author": masked,
            "is_mine": bool(user and user["owner"] == owner),
            "rating": int(r["rating"]),
            "variant_label": r["variant_label"],
            "comment": r["comment"],
            "verified_purchase": bool(r["verified_purchase"]),
            "created_at": utc_text(r["created"]),
        }
        items.append(entry)
        if entry["is_mine"]:
            my_review = entry
    count = len(items)
    avg = round(sum(i["rating"] for i in items) / count, 1) if count else None
    return {
        "product_id": product_id,
        "average_rating": avg,
        "review_count": count,
        "can_review": bool(user and user["role"] == "customer"),
        "my_review": my_review,
        "items": items,
    }


@router.post("/{product_id}/reviews", status_code=201)
def upsert_product_review(product_id: int, body: ReviewCreate, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家账号发表乐器评价")
    if product_id <= 0:
        raise HTTPException(404, "商品不存在")
    verified, bought_variant = _check_verified_purchase(user["owner"], product_id)
    variant = body.variant_label.strip() or bought_variant
    with db() as conn:
        row = conn.execute(
            """INSERT INTO product_review(product_id, owner, rating, variant_label, comment, verified_purchase)
               VALUES(%s, %s, %s, %s, %s, %s)
               ON CONFLICT (product_id, owner) DO UPDATE
               SET rating=EXCLUDED.rating,
                   comment=EXCLUDED.comment,
                   variant_label=CASE WHEN EXCLUDED.variant_label<>'' THEN EXCLUDED.variant_label ELSE product_review.variant_label END,
                   verified_purchase=product_review.verified_purchase OR EXCLUDED.verified_purchase,
                   created=now()
               RETURNING id, owner, rating, variant_label, comment, verified_purchase, created""",
            (product_id, user["owner"], body.rating, variant[:120], body.comment.strip(), verified),
        ).fetchone()
    return {
        "id": str(row["id"]),
        "rating": int(row["rating"]),
        "variant_label": row["variant_label"],
        "comment": row["comment"],
        "verified_purchase": bool(row["verified_purchase"]),
        "created_at": utc_text(row["created"]),
    }


@router.delete("/{product_id}/reviews/mine")
def delete_my_review(product_id: int, user: SessionUser):
    if user["role"] != "customer":
        raise HTTPException(403, "仅限买家账号删除本人评价")
    if product_id <= 0:
        raise HTTPException(404, "商品不存在")
    with db() as conn:
        deleted = conn.execute(
            "DELETE FROM product_review WHERE product_id=%s AND owner=%s RETURNING id",
            (product_id, user["owner"]),
        ).fetchone()
    if not deleted:
        raise HTTPException(404, "未找到本人发表的评价")
    return {"ok": True}


def backfill_store_pickups_and_seed_reviews():
    """Backfill the 6 specialty shops' pickup columns in Postgres and seed authentic musician reviews."""
    from .amap import STORE_LOCATIONS

    with db() as conn:
        for owner, loc in STORE_LOCATIONS.items():
            conn.execute(
                """UPDATE merchant_store
                   SET pickup_address=CASE WHEN pickup_address='' THEN %s ELSE pickup_address END,
                       pickup_city=CASE WHEN pickup_city='' THEN %s ELSE pickup_city END,
                       pickup_location=CASE WHEN pickup_location='' THEN %s ELSE pickup_location END,
                       pickup_hours=CASE WHEN pickup_hours='' THEN %s ELSE pickup_hours END,
                       pickup_phone=CASE WHEN pickup_phone='' THEN %s ELSE pickup_phone END
                   WHERE owner=%s""",
                (loc["address"], loc["city"], loc["location"], loc["hours"], loc["phone"], owner),
            )

        seeded = [
            (84200, "demo1", 5, "原木亮光 · 含原装硬箱", "木鸣工坊出货前把 12 品弦距调到了 2.2mm，开箱直接上台录了一首指弹。云杉桃花芯的中频颗粒感非常通透，箱子里还细心放了 49% 恒湿包。", True, 4),
            (84200, "demo4", 5, "原木亮光 · 含原装硬箱", "去徐汇体验馆自提试弹了两把才定下这把，制琴师现场又帮我微调了八度音准，琴颈握感很顺手。", True, 9),
            (84201, "demo1", 5, "三色日落 · 枫木指板", "枫木指板边缘倒角处理比老款舒服太多，单线圈清音通透，顺丰防震专递双层打包无磕碰。", True, 6),
            (84201, "demo6", 4, "三色日落 · 枫木指板", "音色非常经典，五档切换干净利落。唯一小建议是琴包需要自己另配，不过弦距出厂调得很稳。", True, 12),
            (84202, "demo6", 5, "奥林匹克白 · 玫瑰木指板", "低频扎实不浑浊，Slap 回弹干净，自提验货时工坊师傅顺手帮我调了前后拾音器高度平衡。", True, 5),
            (84203, "demo1", 5, "39 寸标准 · 红雪松单板", "红雪松面板开声很快，高音圆润甜美，用来弹巴萨诺瓦和古典小品性价比很高。", True, 10),
            (84204, "demo2", 5, "37 键键盘版", "四复音模拟波形加上数字多引擎振荡器可玩性太高了，自带空间混响直接进声卡就很好听。", True, 7),
            (84205, "demo2", 5, "哑光炭黑 · 单琴标配", "PHA-4 重锤键感在五千档位基本没对手，德邦大件木架发到北京完好无损，蓝牙连曲谱 App 很省心。", True, 8),
            (84207, "demo3", 5, "2i2 第四代 · 绯红铝壳单机", "四代话放推力明显提升，直推 SM7B 噪声控制很好，Auto Gain 录人声非常方便。", True, 5),
            (84208, "demo3", 5, "经典版 · 300Ω 原装配置", "混音室常青树，中频人声还原极准，戴两小时混音也不夹头，声场工作室发的是全新原封。", True, 6),
            (84209, "demo3", 5, "标准立体声版（含原装电源）", "Cloud 和 Bloom 混响模式一开氛围感直接拉满，配电吉他和模拟合成器都堪称神器。", True, 4),
            (84210, "demo4", 5, "4/4 成人演奏套装（含弓盒松香）", "虎纹枫木背板很漂亮，琴码已经由提琴技师提前修磨好，A 弦和 E 弦过渡顺滑不刺耳。", True, 6),
            (84211, "demo5", 5, "标准五鼓三镲套装", "双层网面鼓皮晚上在家练鼓完全不扰民，回弹接近真鼓，占地也很紧凑。", True, 11),
            (84214, "demo1", 5, "自然原木 · 含原厂硬箱", "东印度玫瑰木背侧带来的低频泛音太迷人了，扫弦动态宽广，绝对可以传代的一把琴。", True, 3),
            (84215, "demo1", 5, "亮光原木 · 含原装琴箱", "ES2 拾音器插箱子几乎不用怎么调 EQ 就有很自然的原声质感，顺丰两日送达。", True, 2),
            (84242, "demo3", 5, "Heritage 传承版 · 雷电 3", "实时挂 UAD 1176 和 Neve 1073 录人声零延迟，声音密度一下就出来了。", True, 4),
            (84243, "demo3", 5, "银灰全铝版 · 含原装便携盒", "RME 驱动稳如磐石，TotalMix 路由自由度极高，出差带去外录放背包里毫无压力。", True, 9),
            (84261, "demo5", 5, "TD-17KVX2 标准套鼓", "独立踩镲架和 12 寸大军鼓手感升级太明显了，蓝牙放伴奏跟练非常爽。", True, 8),
        ]
        now = datetime.now(UTC)
        for pid, owner, rating, variant, comment, verified, days_ago in seeded:
            exists = conn.execute("SELECT 1 FROM account WHERE name=%s", (owner,)).fetchone()
            if not exists:
                continue
            rid = uuid5(NAMESPACE_URL, f"ccshop-review-{pid}-{owner}")
            conn.execute(
                """INSERT INTO product_review(id, product_id, owner, rating, variant_label, comment, verified_purchase, created)
                   VALUES(%s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (product_id, owner) DO NOTHING""",
                (rid, pid, owner, rating, variant, comment, verified, now - timedelta(days=days_ago)),
            )
