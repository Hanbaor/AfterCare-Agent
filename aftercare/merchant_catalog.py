"""Private bridge for the demo mall's merchant catalog and orders."""

import json
import sys
from decimal import Decimal
from uuid import UUID, uuid5

from pymysql.cursors import DictCursor

from .dataset import connect
from .db import db
from .merchant_pickup import order_detail, order_summary, prepare_order
from .merchant_returns import buyer_return_history, review_queue, review_return
from .public_catalog import CATEGORIES
from .storefront import BRAND, variant_label
from .time_format import utc_text


def run(owner, operation, payload):
    if operation == "scope":
        return resolve_stores(payload)
    if operation == "public":
        return public_products(payload)
    if operation == "return_history":
        return buyer_return_history(payload["member"], payload["id"])
    if operation == "buyer_orders":
        return order_summary(payload["member"], payload["refs"])
    if operation == "buyer_order":
        return display_order(order_detail(payload["id"], member=payload["member"]))
    with db() as connection:
        store = connection.execute(
            """SELECT s.id,s.shop,s.manages_legacy_catalog FROM merchant_store s JOIN account a ON a.name=s.owner
               WHERE s.owner=%s AND s.status='APPROVED' AND a.role='merchant' AND a.active"""
            + (" FOR NO KEY UPDATE OF s" if operation in {"create", "variant", "return_decision", "order_ready"} else ""),
            (owner,),
        ).fetchone()
        if not store or store["shop"] != "mall":
            return {"status": 403, "detail": "当前店铺尚未绑定支持商品管理的商城"}
        if operation == "create":
            return create_draft(str(store["id"]), payload)
        store_scope = (BRAND, str(store["id"]), store["manages_legacy_catalog"])
        if operation == "variant":
            return create_variant(store_scope, payload)
        if operation == "returns":
            return review_queue(store_scope, payload)
        if operation == "return_decision":
            return review_return(store_scope, owner, payload)
        if operation == "order":
            return display_order(order_detail(payload["id"], seller=store_scope))
        if operation == "order_ready":
            return prepare_order(store_scope, payload["id"], owner, payload)

    ownership = (str(store["id"]), store["manages_legacy_catalog"])
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        if operation == "image_product":
            cursor.execute(
                """SELECT p.id FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.id=%s AND p.brand_id=%s AND p.delete_status=0
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
                (payload["id"], BRAND, *ownership),
            )
            if not cursor.fetchone():
                return {"status": 404, "detail": "本店没有该商品"}
            return {"store_id": ownership[0]}
        if operation == "catalog":
            cursor.execute(
                """SELECT p.id,p.name,p.publish_status,s.sku_code,s.sp_data,s.stock,
                          CAST(s.price*100 AS SIGNED) AS price_cents,
                          COALESCE(s.lock_stock,0) AS lock_stock
                   FROM pms_product p JOIN pms_sku_stock s ON s.product_id=p.id
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.brand_id=%s AND p.delete_status=0
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                   ORDER BY p.id DESC,s.id LIMIT 51 OFFSET %s""",
                (BRAND, *ownership, 50 * (payload["page"] - 1)),
            )
            rows = cursor.fetchall()
            for row in rows[:50]:
                row["variant"] = variant_label(row.pop("sp_data"), row["sku_code"])
            return {"items": rows[:50], "has_more": len(rows) > 50}
        if operation == "orders":
            cursor.execute(
                """SELECT CAST(o.id AS CHAR) AS order_ref,o.order_sn,o.status,o.create_time,
                          SUM(i.product_quantity) AS quantity,
                          MAX(mp.store_id IS NOT NULL AND ready.order_id IS NULL) AS preparing
                   FROM oms_order o JOIN oms_order_item i ON o.id=i.order_id
                       JOIN pms_product p ON i.product_id=p.id
                       LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                       LEFT JOIN ai_merchant_pickup ready ON ready.order_id=i.order_id AND ready.store_id=mp.store_id
                   WHERE o.delete_status=0 AND p.brand_id=%s
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                   GROUP BY o.id,o.order_sn,o.status,o.create_time
                   ORDER BY o.create_time DESC,o.id DESC LIMIT 51 OFFSET %s""",
                (BRAND, *ownership, 50 * (payload["page"] - 1)),
            )
            rows = cursor.fetchall()
            return {"has_more": len(rows) > 50, "items": [
                {**row, "create_time": utc_text(row["create_time"]), "quantity": int(row["quantity"])}
                for row in rows[:50]
            ]}
        if operation != "update":
            raise ValueError("unknown merchant operation")
        cursor.execute(
            """SELECT p.publish_status,s.stock,COALESCE(s.lock_stock,0) AS lock_stock,
                      CAST(s.price*100 AS SIGNED) AS price_cents
               FROM pms_product p JOIN pms_sku_stock s ON s.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.id=%s AND p.brand_id=%s AND p.delete_status=0 AND s.sku_code=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
               FOR UPDATE""",
            (payload["id"], BRAND, payload["sku"], *ownership),
        )
        sku = cursor.fetchone()
        if not sku:
            return {"status": 404, "detail": "本店没有该商品规格"}
        if sku["stock"] != payload["expected_stock"] or bool(sku["publish_status"]) != payload["expected_published"]:
            return {"status": 409, "detail": "商品数据已被更新，请刷新后再保存"}
        new_price = payload.get("price_cents")
        if new_price is not None and sku["price_cents"] != payload.get("expected_price_cents"):
            return {"status": 409, "detail": "规格售价已被更新，请刷新后再保存"}
        if payload["stock"] < sku["lock_stock"]:
            return {"status": 409, "detail": "库存不能低于订单锁定数量"}
        cursor.execute(
            """UPDATE pms_sku_stock SET stock=%s,price=COALESCE(%s,price)
               WHERE product_id=%s AND sku_code=%s""",
            (payload["stock"], Decimal(new_price) / 100 if new_price is not None else None,
             payload["id"], payload["sku"]),
        )
        cursor.execute(
            "UPDATE pms_product SET publish_status=%s WHERE id=%s AND brand_id=%s",
            (int(payload["published"]), payload["id"], BRAND),
        )
        if new_price is not None:
            refresh_product_price(cursor, payload["id"])
        mall.commit()
        return {"ok": True}


def display_order(order):
    if "sections" not in order:
        return order
    shops = [section["store_id"] for section in order["sections"] if section["store_id"]]
    with db() as connection:
        names = {
            str(row["id"]): row["name"]
            for row in connection.execute(
                "SELECT id,name FROM merchant_store WHERE id=ANY(%s::uuid[]) AND shop='mall' AND status='APPROVED'",
                (shops,),
            ).fetchall()
        }
    for section in order["sections"]:
        section["store_name"] = names.get(section["store_id"], "拾物商城" if section["store_id"] is None else "商城商家")
        for line in section["items"]:
            line["variant_label"] = variant_label(line.pop("attributes"), line["sku"])
    return order


def create_draft(store, payload):
    code = f"AC-MERCHANT-{uuid5(UUID(store), payload['request_id'])}"
    category = payload["category"]
    price = Decimal(payload["price_cents"]) / 100
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT p.id FROM pms_product p JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE mp.store_id=%s AND p.brand_id=%s AND p.product_sn=%s""",
            (store, BRAND, code),
        )
        existing = cursor.fetchone()
        if existing:
            return existing
        cursor.execute(
            """INSERT INTO pms_product(name,product_sn,brand_id,brand_name,product_category_id,
                                      product_category_name,product_attribute_category_id,
                                      publish_status,delete_status,promotion_type,price)
               VALUES(%s,%s,%s,%s,%s,%s,0,0,0,0,%s)""",
            (payload["name"], code, BRAND, payload["brand"], CATEGORIES[category], category, price),
        )
        product_id = cursor.lastrowid
        cursor.execute("INSERT INTO ai_merchant_product VALUES(%s,%s)", (product_id, store))
        insert_variant(cursor, product_id, code, payload)
        mall.commit()
        return {"id": product_id}


def insert_variant(cursor, product_id, code, payload):
    cursor.execute(
        """INSERT INTO pms_sku_stock(product_id,sku_code,price,stock,lock_stock,sp_data)
           VALUES(%s,%s,%s,%s,0,%s)""",
        (product_id, code, Decimal(payload["price_cents"]) / 100, payload["stock"],
         json.dumps([{"key": "规格", "value": payload["variant"]}], ensure_ascii=False)),
    )


def refresh_product_price(cursor, product_id):
    cursor.execute(
        """UPDATE pms_product SET price=(SELECT MIN(price) FROM pms_sku_stock WHERE product_id=%s)
           WHERE id=%s""",
        (product_id, product_id),
    )


def create_variant(ownership, payload):
    product_id = payload["id"]
    identifier = f"{product_id}/{payload['request_id']}"
    code = f"AC-SKU-{uuid5(UUID(ownership[1]), identifier)}"
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT p.id FROM pms_product p
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.id=%s AND p.brand_id=%s AND p.delete_status=0
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
               FOR UPDATE""",
            (product_id, *ownership),
        )
        if not cursor.fetchone():
            return {"status": 404, "detail": "没有找到本店的商品"}
        cursor.execute(
            "SELECT sku_code,sp_data FROM pms_sku_stock WHERE product_id=%s",
            (product_id,),
        )
        rows = cursor.fetchall()
        if any(row["sku_code"] == code for row in rows):
            return {"id": product_id, "sku": code}
        if len(rows) >= 100:
            return {"status": 409, "detail": "单个商品最多支持 100 个规格"}
        if any(variant_label(row["sp_data"], row["sku_code"]).casefold() == payload["variant"].casefold() for row in rows):
            return {"status": 409, "detail": "商品已有同名规格"}
        insert_variant(cursor, product_id, code, payload)
        refresh_product_price(cursor, product_id)
        mall.commit()
        return {"id": product_id, "sku": code}


def resolve_stores(payload):
    """Resolve ownership from catalog or purchaser-scoped order and cart records."""
    category = payload["category"]
    from_catalog = """FROM pms_product p
                      LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id"""
    args = [BRAND]
    filters = ["p.brand_id=%s"]
    if category in {"catalog_read", "cart_write"} and not payload.get("current_cart"):
        if product_ids := payload.get("products"):
            filters.append("p.id IN %s")
            args.append(tuple(product_ids))
        else:
            filters.extend(("p.publish_status=1", "p.delete_status=0"))
    elif payload.get("current_cart"):
        condition = """EXISTS (SELECT 1 FROM oms_cart_item cart WHERE cart.product_id=p.id
                              AND cart.member_id=%s AND cart.delete_status=0)"""
        args.append(payload["member"])
        if skus := payload.get("skus"):
            condition += " OR EXISTS (SELECT 1 FROM pms_sku_stock sku WHERE sku.product_id=p.id AND sku.sku_code IN %s)"
            args.append(tuple(skus))
        filters.append(f"({condition})")
    else:
        from_catalog += """ JOIN oms_order_item i ON i.product_id=p.id
                            JOIN oms_order o ON o.id=i.order_id"""
        filters.extend(("o.member_id=%s", "o.delete_status=0"))
        args.append(payload["member"])
        if item := payload.get("item"):
            filters.append(
                "o.id=(SELECT order_id FROM oms_order_item WHERE id=%s)"
                if payload.get("whole_order") else "i.id=%s"
            )
            args.append(int(item) if item.isdecimal() else 0)
        if order := payload.get("order"):
            filters.append("(o.id=%s OR o.order_sn=%s)")
            args.extend((int(order) if order.isdecimal() else 0, order))
        if application := payload.get("application"):
            from_catalog += """ JOIN oms_order_return_apply a ON a.order_id=o.id AND a.product_id=p.id
                                 LEFT JOIN ai_return_item_link link ON link.application_id=a.id"""
            filters.extend(("a.id=%s", "(link.order_item_id IS NULL OR link.order_item_id=i.id)"))
            args.append(int(application) if application.isdecimal() else 0)
    with connect() as mall, mall.cursor() as cursor:
        cursor.execute(
            "SELECT DISTINCT mp.store_id " + from_catalog + " WHERE " + " AND ".join(filters),
            args,
        )
        return {"stores": [row[0] for row in cursor.fetchall()]}


def public_products(payload):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        if product_ids := payload.get("ids"):
            cursor.execute(
                """SELECT p.id,mp.store_id FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id WHERE p.id IN %s""",
                (tuple(product_ids),),
            )
            return {"items": cursor.fetchall()}

        order = {
            "featured": "p.id DESC",
            "low": "p.price ASC,p.id ASC",
            "high": "p.price DESC,p.id DESC",
        }[payload["sort"]]
        scope = """FROM pms_product p LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.brand_id=%s AND p.publish_status=1 AND p.delete_status=0
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))"""
        args = [BRAND, payload["store"], payload["legacy"]]
        if payload["category"] != "全部":
            scope += " AND p.product_category_id=%s"
            args.append(CATEGORIES[payload["category"]])
        if keyword := payload.get("keyword"):
            scope += " AND LOCATE(%s,p.name)>0"
            args.append(keyword)
        cursor.execute("SELECT COUNT(*) AS total " + scope, args)
        total = cursor.fetchone()["total"]
        cursor.execute(
            "SELECT p.id,p.name,p.price,p.product_category_name AS productCategoryName "
            + scope + " ORDER BY " + order + " LIMIT 24 OFFSET %s",
            (*args, 24 * (payload["page"] - 1)),
        )
        return {"items": cursor.fetchall(), "total": total}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(run(sys.argv[1], sys.argv[2], json.load(sys.stdin)), default=str))
