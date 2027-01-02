"""Private bridge for the demo mall's merchant catalog and orders."""

import json
import sys
from decimal import Decimal
from uuid import UUID, uuid5

from pymysql.cursors import DictCursor

from .dataset import connect
from .db import db
from .merchant_pickup import confirm_receipt, order_detail, order_summary, prepare_order, set_order_fulfillment
from .merchant_returns import buyer_return_history, review_queue, review_return
from .public_catalog import CATEGORIES
from .product_images import cover_images
from .storefront import BRAND, variant_label
from .time_format import utc_text


def run(owner, operation, payload):
    if operation == "scope":
        return resolve_stores(payload)
    if operation == "public":
        return public_products(payload)
    if operation == "browse":
        return browse_products(payload)
    if operation == "shop_counts":
        return shop_counts(payload)
    if operation == "products_by_ids":
        return products_by_ids(payload.get("ids") or [])
    if operation == "store_meta":
        return store_catalog_meta(payload["store"], bool(payload.get("legacy")))
    if operation == "first_skus":
        return first_skus_by_products(payload.get("ids") or [])
    if operation == "return_history":
        return buyer_return_history(payload["member"], payload["id"])
    if operation == "buyer_orders":
        return order_summary(payload["member"], payload["refs"])
    if operation == "buyer_order":
        return display_order(order_detail(payload["id"], member=payload["member"]))
    if operation == "set_fulfillment":
        return set_order_fulfillment(payload["member"], payload["id"], payload)
    if operation == "confirm_receipt":
        return confirm_receipt(payload["member"], payload["id"])
    if operation == "buyer_pending_returns":
        return buyer_pending_returns(payload["member"])
    if operation == "buyer_purchased_product":
        return buyer_purchased_product(payload["member"], payload["product_id"])
    with db() as connection:
        store = connection.execute(
            """SELECT s.id,s.shop,s.manages_legacy_catalog FROM merchant_store s JOIN account a ON a.name=s.owner
               WHERE s.owner=%s AND s.status='APPROVED' AND a.role='merchant' AND a.active"""
            + (" FOR NO KEY UPDATE OF s" if operation in {"create", "update_product", "variant", "return_decision", "order_ready"} else ""),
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
        if operation == "update_product":
            return update_product_info(store_scope, payload)
        if operation == "overview":
            return store_overview_stats(store_scope)
        if operation == "copilot_snapshot":
            return copilot_snapshot(store_scope)
        if operation == "return_detail":
            return return_claim_detail(store_scope, payload["id"])
        if operation == "store_ticket_scope":
            return store_ticket_scope(store_scope)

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
                """SELECT p.id,p.name,p.brand_name,p.product_category_name,COALESCE(p.sub_title,'') AS description,
                          p.publish_status,s.sku_code,s.sp_data,s.stock,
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
                          COALESCE(o.delivery_company,'') AS delivery_company,
                          COALESCE(o.delivery_sn,'') AS delivery_sn,
                          SUM(i.product_quantity) AS quantity,
                          MAX(mp.store_id IS NOT NULL AND ready.order_id IS NULL) AS preparing
                   FROM oms_order o JOIN oms_order_item i ON o.id=i.order_id
                       JOIN pms_product p ON i.product_id=p.id
                       LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                       LEFT JOIN ai_merchant_pickup ready ON ready.order_id=i.order_id AND ready.store_id=mp.store_id
                   WHERE o.delete_status=0 AND p.brand_id=%s
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                   GROUP BY o.id,o.order_sn,o.status,o.create_time,o.delivery_company,o.delivery_sn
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
    product_ids = list({
        line["product_id"]
        for section in order["sections"]
        for line in section["items"]
        if line.get("product_id")
    })
    images = cover_images(product_ids) if product_ids else {}
    for section in order["sections"]:
        section["store_name"] = names.get(section["store_id"], "CC Shop 自营" if section["store_id"] is None else "认证乐器行")
        for line in section["items"]:
            line["variant_label"] = variant_label(line.pop("attributes"), line["sku"])
            line["image_url"] = images.get(line.get("product_id"))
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
            """INSERT INTO pms_product(name,sub_title,product_sn,brand_id,brand_name,product_category_id,
                                      product_category_name,product_attribute_category_id,
                                      publish_status,delete_status,promotion_type,price)
               VALUES(%s,%s,%s,%s,%s,%s,%s,0,%s,0,0,%s)""",
            (
                payload["name"],
                (payload.get("description") or "").strip()[:240],
                code,
                BRAND,
                payload["brand"],
                CATEGORIES[category],
                category,
                int(bool(payload.get("published"))),
                price,
            ),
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
            "featured": "CASE WHEN p.id > 84275 THEN 0 WHEN p.id BETWEEN 84200 AND 84211 THEN 1 WHEN p.id BETWEEN 84214 AND 84266 THEN 2 WHEN (p.id BETWEEN 84212 AND 84213 OR p.id BETWEEN 84267 AND 84275) THEN 3 ELSE 4 END, p.id ASC",
            "newest": "p.id DESC",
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




def update_product_info(ownership, payload):
    product_id = payload["id"]
    category = payload["category"]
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
            """UPDATE pms_product
               SET name=%s, brand_name=%s, product_category_id=%s,
                   product_category_name=%s, sub_title=%s
               WHERE id=%s AND brand_id=%s""",
            (
                payload["name"].strip(),
                payload["brand"].strip(),
                CATEGORIES[category],
                category,
                (payload.get("description") or "").strip()[:240],
                product_id,
                BRAND,
            ),
        )
        mall.commit()
        return {"ok": True, "id": product_id}


def store_overview_stats(ownership):
    brand_id, store_id, legacy = ownership
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT COUNT(DISTINCT p.id) AS product_count,
                      COUNT(DISTINCT CASE WHEN p.publish_status=1 THEN p.id END) AS published_count,
                      COUNT(DISTINCT CASE WHEN (s.stock - COALESCE(s.lock_stock,0)) <= 5 THEN s.id END) AS low_stock_skus
               FROM pms_product p
               JOIN pms_sku_stock s ON s.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.brand_id=%s AND p.delete_status=0
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
            (brand_id, store_id, legacy),
        )
        cat = cursor.fetchone() or {}
        cursor.execute(
            """SELECT COUNT(DISTINCT o.id) AS pending_orders
               FROM oms_order o
               JOIN oms_order_item i ON o.id=i.order_id
               JOIN pms_product p ON i.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               LEFT JOIN ai_merchant_pickup ready ON ready.order_id=i.order_id AND ready.store_id=mp.store_id
               WHERE o.delete_status=0 AND o.status=2 AND p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                 AND (mp.store_id IS NOT NULL AND ready.order_id IS NULL)""",
            (brand_id, store_id, legacy),
        )
        pending_orders = (cursor.fetchone() or {}).get("pending_orders", 0)
        cursor.execute(
            """SELECT COUNT(DISTINCT a.id) AS pending_returns
               FROM oms_order_return_apply a
               JOIN ai_return_item_link link ON link.application_id=a.id
               JOIN oms_order_item i ON i.id=link.order_item_id AND i.order_id=a.order_id
                   AND i.product_id=a.product_id
               JOIN oms_order o ON o.id=i.order_id
               JOIN pms_product p ON p.id=i.product_id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE o.delete_status=0 AND a.status IN (0, 1) AND p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
            (brand_id, store_id, legacy),
        )
        pending_returns = (cursor.fetchone() or {}).get("pending_returns", 0)
        return {
            "store_id": store_id,
            "product_count": int(cat.get("product_count") or 0),
            "published_count": int(cat.get("published_count") or 0),
            "low_stock_skus": int(cat.get("low_stock_skus") or 0),
            "pending_orders": int(pending_orders or 0),
            "pending_returns": int(pending_returns or 0),
        }


def shop_counts(payload):
    counts = {}
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        for shop in payload.get("stores", []):
            cursor.execute(
                """SELECT COUNT(*) AS n
                   FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   WHERE p.brand_id=%s AND p.publish_status=1 AND p.delete_status=0
                     AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
                (BRAND, shop["id"], bool(shop.get("legacy"))),
            )
            counts[shop["id"]] = int(cursor.fetchone()["n"])
    return {"counts": counts}


def browse_products(payload):
    order = {
        "featured": "CASE WHEN p.id > 84275 THEN 0 WHEN p.id BETWEEN 84200 AND 84211 THEN 1 WHEN p.id BETWEEN 84214 AND 84266 THEN 2 WHEN (p.id BETWEEN 84212 AND 84213 OR p.id BETWEEN 84267 AND 84275) THEN 3 ELSE 4 END, p.id ASC",
        "newest": "p.id DESC",
        "low": "p.price ASC,p.id ASC",
        "high": "p.price DESC,p.id DESC",
    }[payload["sort"]]
    base_from = """FROM pms_product p
                   LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
                   LEFT JOIN (
                       SELECT product_id, SUM(GREATEST(0, stock - COALESCE(lock_stock, 0))) AS stock_total
                       FROM pms_sku_stock GROUP BY product_id
                   ) st ON st.product_id=p.id"""
    where = ["p.brand_id=%s", "p.publish_status=1", "p.delete_status=0"]
    args = [BRAND]
    if payload.get("store"):
        where.append("(mp.store_id=%s OR (%s AND mp.store_id IS NULL))")
        args.extend((payload["store"], bool(payload.get("legacy"))))
    if payload.get("category") and payload["category"] != "全部":
        where.append("p.product_category_id=%s")
        args.append(CATEGORIES[payload["category"]])
    if keyword := payload.get("keyword"):
        where.append("(LOCATE(%s,p.name)>0 OR LOCATE(%s,COALESCE(p.brand_name,''))>0 OR LOCATE(%s,COALESCE(p.sub_title,''))>0)")
        args.extend((keyword, keyword, keyword))
    if brand := payload.get("brand"):
        where.append("p.brand_name=%s")
        args.append(brand)
    if payload.get("min_price") is not None:
        where.append("p.price >= %s")
        args.append(Decimal(payload["min_price"]) / 100)
    if payload.get("max_price") is not None:
        where.append("p.price <= %s")
        args.append(Decimal(payload["max_price"]) / 100)
    if payload.get("in_stock"):
        where.append("COALESCE(st.stock_total, 0) > 0")

    where_sql = " WHERE " + " AND ".join(where)
    # Also compute per-category counts ignoring only the category filter itself
    cat_where = ["p.brand_id=%s", "p.publish_status=1", "p.delete_status=0"]
    cat_args = [BRAND]
    if payload.get("store"):
        cat_where.append("(mp.store_id=%s OR (%s AND mp.store_id IS NULL))")
        cat_args.extend((payload["store"], bool(payload.get("legacy"))))
    if keyword := payload.get("keyword"):
        cat_where.append("(LOCATE(%s,p.name)>0 OR LOCATE(%s,COALESCE(p.brand_name,''))>0 OR LOCATE(%s,COALESCE(p.sub_title,''))>0)")
        cat_args.extend((keyword, keyword, keyword))
    if brand := payload.get("brand"):
        cat_where.append("p.brand_name=%s")
        cat_args.append(brand)
    if payload.get("min_price") is not None:
        cat_where.append("p.price >= %s")
        cat_args.append(Decimal(payload["min_price"]) / 100)
    if payload.get("max_price") is not None:
        cat_where.append("p.price <= %s")
        cat_args.append(Decimal(payload["max_price"]) / 100)
    if payload.get("in_stock"):
        cat_where.append("COALESCE(st.stock_total, 0) > 0")
    cat_where_sql = " WHERE " + " AND ".join(cat_where)

    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute("SELECT COUNT(*) AS total " + base_from + where_sql, args)
        total = int(cursor.fetchone()["total"])
        cursor.execute(
            """SELECT p.id, p.name, p.brand_name, COALESCE(p.sub_title,'') AS sub_title,
                      p.price, p.product_category_name AS productCategoryName,
                      COALESCE(st.stock_total, 0) AS stock_total """
            + base_from + where_sql + " ORDER BY " + order + " LIMIT 24 OFFSET %s",
            (*args, 24 * (payload["page"] - 1)),
        )
        items = cursor.fetchall()
        cursor.execute(
            "SELECT p.product_category_name AS cat, COUNT(*) AS n "
            + base_from + cat_where_sql + " GROUP BY p.product_category_name",
            cat_args,
        )
        category_counts = {row["cat"]: int(row["n"]) for row in cursor.fetchall()}
        brand_where = ["p.brand_id=%s", "p.publish_status=1", "p.delete_status=0", "p.brand_name IS NOT NULL", "p.brand_name <> ''"]
        brand_args = [BRAND]
        if payload.get("store"):
            brand_where.append("(mp.store_id=%s OR (%s AND mp.store_id IS NULL))")
            brand_args.extend((payload["store"], bool(payload.get("legacy"))))
        cursor.execute(
            """SELECT DISTINCT p.brand_name
               FROM pms_product p
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE """ + " AND ".join(brand_where) + " ORDER BY p.brand_name ASC LIMIT 60",
            brand_args,
        )
        brands = [row["brand_name"] for row in cursor.fetchall()]
        return {"items": items, "total": total, "brands": brands, "category_counts": category_counts}




def copilot_snapshot(ownership):
    brand_id, store_id, legacy = ownership
    overview = store_overview_stats(ownership)
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT p.id, p.name, p.product_category_name AS category, s.sku_code, s.sp_data,
                      GREATEST(0, s.stock - COALESCE(s.lock_stock, 0)) AS available_stock,
                      CAST(s.price*100 AS SIGNED) AS price_cents
               FROM pms_product p
               JOIN pms_sku_stock s ON s.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.brand_id=%s AND p.delete_status=0
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                 AND GREATEST(0, s.stock - COALESCE(s.lock_stock, 0)) <= 5
               ORDER BY available_stock ASC, p.id DESC LIMIT 50""",
            (brand_id, store_id, legacy),
        )
        low_stock = [
            {
                "product_id": r["id"],
                "name": r["name"],
                "category": r["category"],
                "sku": r["sku_code"],
                "sku_code": r["sku_code"],
                "variant": variant_label(r["sp_data"], r["sku_code"]),
                "available_stock": int(r["available_stock"]),
                "price_cents": int(r["price_cents"]),
                "price_yuan": round(int(r["price_cents"]) / 100, 2),
            }
            for r in cursor.fetchall()
        ]
        cursor.execute(
            """SELECT o.id, o.order_sn, o.delivery_company, o.create_time,
                      SUM(i.product_quantity) AS qty,
                      GROUP_CONCAT(i.product_name SEPARATOR '、') AS items
               FROM oms_order o
               JOIN oms_order_item i ON o.id=i.order_id
               JOIN pms_product p ON i.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               LEFT JOIN ai_merchant_pickup ready ON ready.order_id=i.order_id AND ready.store_id=mp.store_id
               WHERE o.delete_status=0 AND o.status=2 AND p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
                 AND (mp.store_id IS NOT NULL AND ready.order_id IS NULL)
               GROUP BY o.id, o.order_sn, o.delivery_company, o.create_time
               ORDER BY o.create_time DESC LIMIT 10""",
            (brand_id, store_id, legacy),
        )
        pending_orders = [
            {
                "order_ref": str(r["id"]),
                "order_sn": r["order_sn"],
                "fulfillment": r["delivery_company"] or "到店自提",
                "qty": int(r["qty"]),
                "items": r["items"],
                "create_time": utc_text(r["create_time"]),
            }
            for r in cursor.fetchall()
        ]
        cursor.execute(
            """SELECT a.id, a.order_sn, a.product_name, a.product_count,
                      CAST(ROUND(a.return_amount*100) AS SIGNED) AS amount_cents,
                      a.status, COALESCE(a.reason,'') AS reason, COALESCE(a.description,'') AS description,
                      a.create_time
               FROM oms_order_return_apply a
               JOIN pms_product p ON a.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE a.status IN (0, 1) AND p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
               ORDER BY a.id DESC LIMIT 10""",
            (brand_id, store_id, legacy),
        )
        pending_returns = [
            {
                "claim_id": str(r["id"]),
                "order_sn": r["order_sn"],
                "product": r["product_name"],
                "qty": int(r["product_count"] or 1),
                "amount_yuan": round(int(r["amount_cents"] or 0) / 100, 2),
                "status": "待商家审核" if r["status"] == 0 else "退货中待收货",
                "reason": r["description"] or r["reason"] or "未填写",
                "created_at": utc_text(r["create_time"]),
            }
            for r in cursor.fetchall()
        ]
    return {
        "overview": overview,
        "low_stock": low_stock,
        "pending_orders": pending_orders,
        "pending_returns": pending_returns,
    }


def return_claim_detail(ownership, ref):
    brand_id, store_id, legacy = ownership
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT a.id, a.order_sn, a.product_id, a.product_name, p.product_category_name AS category,
                      a.product_count, CAST(ROUND(a.return_amount*100) AS SIGNED) AS amount_cents,
                      a.status, COALESCE(a.reason,'') AS reason, COALESCE(a.description,'') AS description,
                      COALESCE(a.handle_note,'') AS handle_note, a.create_time
               FROM oms_order_return_apply a
               JOIN pms_product p ON a.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE a.id=%s AND p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
            (ref, brand_id, store_id, legacy),
        )
        row = cursor.fetchone()
        if not row:
            return {"status": 404, "detail": "没有找到本店的该条售后申请"}
        return {
            "id": str(row["id"]),
            "order_sn": row["order_sn"],
            "product_id": int(row["product_id"]),
            "title": row["product_name"],
            "category": row["category"],
            "quantity": int(row["product_count"] or 1),
            "amount_yuan": round(int(row["amount_cents"] or 0) / 100, 2),
            "status": int(row["status"]),
            "reason": row["description"] or row["reason"] or "未填写",
            "buyer_note": row["handle_note"],
            "created_at": utc_text(row["create_time"]),
        }


def store_ticket_scope(ownership):
    brand_id, store_id, legacy = ownership
    with connect() as mall, mall.cursor() as cursor:
        cursor.execute(
            """SELECT p.id FROM pms_product p
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.brand_id=%s AND p.delete_status=0
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))""",
            (brand_id, store_id, legacy),
        )
        product_ids = [int(r[0]) for r in cursor.fetchall()]
        cursor.execute(
            """SELECT DISTINCT CAST(i.id AS CHAR)
               FROM oms_order_item i
               JOIN pms_product p ON i.product_id=p.id
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.brand_id=%s
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
               LIMIT 2000""",
            (brand_id, store_id, legacy),
        )
        order_items = [str(r[0]) for r in cursor.fetchall()]
        return {"product_ids": product_ids, "order_items": order_items}


def products_by_ids(product_ids):
    clean = [int(i) for i in product_ids if str(i).isdecimal()][:60]
    if not clean:
        return {"items": []}
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT p.id, p.name, p.brand_name, p.product_category_name AS productCategoryName,
                      p.price, p.sub_title, mp.store_id,
                      COALESCE(st.stock_total, 0) AS stock_total
               FROM pms_product p
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               LEFT JOIN (
                   SELECT product_id, SUM(GREATEST(0, stock - COALESCE(lock_stock, 0))) AS stock_total
                   FROM pms_sku_stock GROUP BY product_id
               ) st ON st.product_id=p.id
               WHERE p.id IN %s AND p.delete_status=0 AND p.publish_status=1""",
            (tuple(clean),),
        )
        return {"items": cursor.fetchall()}


def store_catalog_meta(store_id, legacy):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT p.id, p.name, p.brand_name, p.product_category_name AS category
               FROM pms_product p
               LEFT JOIN ai_merchant_product mp ON mp.product_id=p.id
               WHERE p.brand_id=%s AND p.publish_status=1 AND p.delete_status=0
                 AND (mp.store_id=%s OR (%s AND mp.store_id IS NULL))
               ORDER BY p.id ASC""",
            (BRAND, store_id, legacy),
        )
        rows = cursor.fetchall()
    cat_counts = {}
    brands = []
    seen_brands = set()
    names = {}
    for r in rows:
        cat = r["category"] or "其他"
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
        b = (r["brand_name"] or "").strip()
        if b and b not in seen_brands:
            seen_brands.add(b)
            brands.append(b)
        names[str(r["id"])] = r["name"]
    return {
        "product_ids": [int(r["id"]) for r in rows],
        "product_names": names,
        "product_count": len(rows),
        "category_counts": cat_counts,
        "brands": brands,
    }


def first_skus_by_products(product_ids):
    clean = [int(i) for i in product_ids if str(i).isdecimal()][:60]
    if not clean:
        return {"skus": {}}
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT product_id, sku_code, sp_data,
                      CAST(ROUND(price * 100) AS SIGNED) AS price_cents,
                      GREATEST(0, stock - COALESCE(lock_stock, 0)) AS avail
               FROM pms_sku_stock
               WHERE product_id IN %s AND GREATEST(0, stock - COALESCE(lock_stock, 0)) > 0
               ORDER BY product_id ASC, price ASC, id ASC""",
            (tuple(clean),),
        )
        rows = cursor.fetchall()
    out = {}
    for r in rows:
        pid = str(r["product_id"])
        if pid not in out:
            out[pid] = {
                "sku": r["sku_code"],
                "label": variant_label(r.get("sp_data"), r["sku_code"]),
                "price_cents": int(r["price_cents"] or 0),
                "stock": int(r["avail"] or 0),
            }
    return {"skus": out}


def buyer_purchased_product(member, product_id):
    with connect() as mall, mall.cursor(DictCursor) as cursor:
        cursor.execute(
            """SELECT i.product_attr, i.product_sku_code
               FROM oms_order o JOIN oms_order_item i ON o.id=i.order_id
               WHERE o.member_id=%s AND o.delete_status=0 AND o.status IN (2, 3) AND i.product_id=%s
               ORDER BY o.id DESC LIMIT 1""",
            (member, product_id),
        )
        row = cursor.fetchone()
    if not row:
        return {"purchased": False, "variant_label": ""}
    return {"purchased": True, "variant_label": variant_label(row["product_attr"], row["product_sku_code"])}




def buyer_pending_returns(member):
    with connect() as mall, mall.cursor() as cursor:
        cursor.execute(
            """SELECT COUNT(*) FROM oms_order_return_apply a
               JOIN oms_order o ON o.id=a.order_id
               WHERE o.member_id=%s AND o.delete_status=0 AND a.status IN (0, 1)""",
            (int(member),),
        )
        return {"count": int(cursor.fetchone()[0] or 0)}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(run(sys.argv[1], sys.argv[2], json.load(sys.stdin)), default=str))
