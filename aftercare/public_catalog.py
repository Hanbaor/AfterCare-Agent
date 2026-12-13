"""Published CC Shop musical instrument catalog, curated specialty shops, and studio gallery seeding."""

import hashlib
import json
import secrets
from decimal import Decimal
from pathlib import Path

from .config import ROOT

MARKET_REFERENCE = ROOT / "data/catalog/marketplace_reference.json"
IMAGE_DIR = ROOT / "data/catalog/images"

CATEGORIES = {
    "音频与效果器": 83100,
    "吉他与贝斯": 83101,
    "键盘与合成器": 83102,
    "管弦与打击乐": 83103,
    "琴弦与配件": 83104,
}
CATEGORY_NAMES = tuple(CATEGORIES.keys())
DISPLAY_CATEGORIES = (
    "吉他与贝斯",
    "键盘与合成器",
    "管弦与打击乐",
    "音频与效果器",
    "琴弦与配件",
)

SPECIALTY_SHOPS = [
    {
        "owner": "cc_guitar_atelier",
        "name": "木鸣吉他与贝斯工坊",
        "contact_email": "atelier@ccatelier.top",
        "note": "认证原声/电声吉他专营店，出货前由制琴师校准弦距与八度音准",
    },
    {
        "owner": "cc_synth_studio",
        "name": "脉冲合成器与录音音频室",
        "contact_email": "studio@ccatelier.top",
        "note": "认证键盘、模拟合成器与专业录音监听专营店",
    },
    {
        "owner": "cc_orchestra_care",
        "name": "爱乐管弦打击与配件行",
        "contact_email": "orchestra@ccatelier.top",
        "note": "认证管弦乐器、电鼓及原装琴弦护理专营店",
    },
]

PRODUCTS = {
    row["id"]: row for row in json.loads(MARKET_REFERENCE.read_text(encoding="utf-8"))
}


def install_demo_offers(cursor):
    cursor.execute("SELECT id FROM pms_product WHERE brand_id=83099 AND product_sn LIKE 'AC-PUBLIC-%'")
    stale_public = [r[0] for r in cursor.fetchall() if r[0] not in PRODUCTS]
    if stale_public:
        fmt = ",".join(["%s"] * len(stale_public))
        cursor.execute(f"UPDATE pms_product SET delete_status=1,publish_status=0 WHERE id IN ({fmt})", stale_public)

    for name, cat_id in CATEGORIES.items():
        cursor.execute(
            "INSERT INTO pms_product_category(id,name,parent_id,level,show_status) "
            "VALUES(%s,%s,0,0,1) ON DUPLICATE KEY UPDATE name=VALUES(name),show_status=1",
            (cat_id, name),
        )
    for product_id, row in PRODUCTS.items():
        serial = f"AC-PUBLIC-{product_id}"
        variants = row.get("variants") or [
            {"label": row["model"], "price_cents": row["price_cents"], "stock": row["stock"]}
        ]
        min_price = Decimal(min(v["price_cents"] for v in variants)) / 100
        subtitle = (row.get("description") or "")[:255]
        cursor.execute(
            "INSERT INTO pms_product(id,name,sub_title,product_sn,brand_id,brand_name,"
            "delete_status,publish_status,product_category_id,product_category_name,"
            "product_attribute_category_id,promotion_type,price) "
            "VALUES(%s,%s,%s,%s,83099,%s,0,1,%s,%s,0,0,%s) "
            "ON DUPLICATE KEY UPDATE name=VALUES(name),sub_title=VALUES(sub_title),"
            "brand_name=VALUES(brand_name),product_category_id=VALUES(product_category_id),"
            "product_category_name=VALUES(product_category_name),price=VALUES(price),"
            "publish_status=1,delete_status=0",
            (
                product_id,
                row["name"],
                subtitle,
                serial,
                row["brand"],
                CATEGORIES[row["category"]],
                row["category"],
                min_price,
            ),
        )
        cursor.execute("SELECT product_sn FROM pms_product WHERE id=%s", (product_id,))
        if cursor.fetchone() != (serial,):
            raise RuntimeError(f"商品编号 {product_id} 已用于另一条记录")
        for idx, variant in enumerate(variants):
            sku_id = product_id + 100000 + idx * 1000
            sku_code = f"{serial}-{idx + 1:02d}"
            v_price = Decimal(variant["price_cents"]) / 100
            sp_data = json.dumps(
                [{"key": "规格", "value": variant["label"]}], ensure_ascii=False
            )
            cursor.execute(
                "INSERT INTO pms_sku_stock(id,product_id,sku_code,price,stock,sp_data) "
                "VALUES(%s,%s,%s,%s,%s,%s) "
                "ON DUPLICATE KEY UPDATE price=VALUES(price),sp_data=VALUES(sp_data)",
                (sku_id, product_id, sku_code, v_price, variant["stock"], sp_data),
            )


def seed_curated_merchants_and_images(mall_cursor=None):
    """Idempotently seed CC Shop specialty stores, product ownership, and studio WebP images."""
    from PIL import Image
    from . import auth
    from .db import db
    from .product_images import web_renditions

    creds_path = ROOT / ".runtime/accounts.json"
    creds = json.loads(creds_path.read_text()) if creds_path.exists() else {}
    creds_changed = False
    store_ids = {}
    default_grants = [
        "cart_write",
        "catalog_read",
        "order_read",
        "return_prepare",
        "return_submit",
        "service_request",
    ]

    with db() as connection:
        for shop in SPECIALTY_SHOPS:
            owner = shop["owner"]
            if owner not in creds:
                creds[owner] = secrets.token_urlsafe(16)
                creds_changed = True
            connection.execute(
                "INSERT INTO account(name,password,role,active) VALUES(%s,%s,'merchant',true) "
                "ON CONFLICT (name) DO NOTHING",
                (owner, auth.hasher.hash(creds[owner])),
            )
            existing = connection.execute(
                "SELECT id FROM merchant_store WHERE owner=%s", (owner,)
            ).fetchone()
            if existing:
                store_id = existing["id"]
                connection.execute(
                    "UPDATE merchant_store SET name=%s,contact_email=%s,status='APPROVED',"
                    "shop='mall',note=%s,agent_requested_at=COALESCE(agent_requested_at,now()),"
                    "agent_enabled=true,permissions=%s WHERE id=%s",
                    (shop["name"], shop["contact_email"], shop["note"], default_grants, store_id),
                )
            else:
                store_id = connection.execute(
                    "INSERT INTO merchant_store(owner,name,contact_email,status,shop,note,"
                    "manages_legacy_catalog,agent_requested_at,agent_enabled,permissions) "
                    "VALUES(%s,%s,%s,'APPROVED','mall',%s,false,now(),true,%s) RETURNING id",
                    (owner, shop["name"], shop["contact_email"], shop["note"], default_grants),
                ).fetchone()["id"]
            store_ids[owner] = str(store_id)

        # Seed studio WebP images into product_image for flagship products
        image_cache = {}
        for product_id, row in PRODUCTS.items():
            owner = row.get("shop_owner")
            img_name = row.get("image")
            if not owner or owner not in store_ids or not img_name:
                continue
            img_path = IMAGE_DIR / img_name
            if not img_path.is_file():
                continue
            if img_name not in image_cache:
                with Image.open(img_path) as pic:
                    width, height, full, thumb = web_renditions(pic)
                sha = hashlib.sha256(full).hexdigest()
                image_cache[img_name] = (sha, width, height, full, thumb)
            sha, width, height, full, thumb = image_cache[img_name]
            store_id = store_ids[owner]
            has_any = connection.execute(
                "SELECT 1 FROM product_image WHERE store_id=%s AND product_id=%s LIMIT 1",
                (store_id, product_id),
            ).fetchone()
            connection.execute(
                "INSERT INTO product_image(store_id,product_id,sha256,width,height,full_image,thumbnail,featured) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (store_id, product_id, sha256) DO NOTHING",
                (store_id, product_id, sha, width, height, full, thumb, not has_any),
            )

    if creds_changed and creds_path.parent.exists():
        creds_path.write_text(json.dumps(creds, indent=2))

    def link_products(cur):
        for product_id, row in PRODUCTS.items():
            owner = row.get("shop_owner")
            if owner in store_ids:
                cur.execute(
                    "INSERT INTO ai_merchant_product(product_id,store_id) VALUES(%s,%s) "
                    "ON DUPLICATE KEY UPDATE store_id=VALUES(store_id)",
                    (product_id, store_ids[owner]),
                )

    if mall_cursor is not None:
        link_products(mall_cursor)
    else:
        from .dataset import connect
        with connect() as mall, mall.cursor() as cur:
            link_products(cur)
            mall.commit()
    return store_ids
