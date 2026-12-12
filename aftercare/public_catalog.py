"""Published manufacturer facts and local demonstration offers."""

import json
from decimal import Decimal

from .config import ROOT

MARKET_REFERENCE = ROOT / "data/catalog/marketplace_reference.json"
CATEGORIES = {"数码配件": 83100, "日常随行": 83101, "居家用品": 83102}
PRODUCTS = {row["id"]: row for row in json.loads(MARKET_REFERENCE.read_text(encoding="utf-8"))}


def install_demo_offers(cursor):
    for product_id, row in PRODUCTS.items():
        serial = f"AC-PUBLIC-{product_id}"
        price = Decimal(row["price_cents"]) / 100
        cursor.execute(
            "INSERT INTO pms_product(id,name,product_sn,brand_id,brand_name,"
            "delete_status,publish_status,product_category_id,product_category_name,"
            "product_attribute_category_id,promotion_type,price) "
            "VALUES(%s,%s,%s,83099,%s,0,1,%s,%s,0,0,%s) ON DUPLICATE KEY UPDATE id=id",
            (product_id, row["name"], serial, row["brand"],
             CATEGORIES[row["category"]], row["category"], price),
        )
        cursor.execute("SELECT product_sn FROM pms_product WHERE id=%s", (product_id,))
        if cursor.fetchone() != (serial,):
            raise RuntimeError(f"商品编号 {product_id} 已用于另一条记录")
        cursor.execute(
            "INSERT INTO pms_sku_stock(id,product_id,sku_code,price,stock,sp_data) "
            "VALUES(%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
            (product_id + 100000, product_id, serial + "-01", price, row["stock"],
             json.dumps([{"key": "型号", "value": row["model"]}], ensure_ascii=False)),
        )
