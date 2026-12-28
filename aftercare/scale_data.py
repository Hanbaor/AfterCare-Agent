"""Deterministic, resumable synthetic retail volume. Owns only the SC1 namespace."""

import hashlib
import json
import secrets
import time
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from .config import ROOT
from .dataset import connect, NAMES
from .db import db
from .auth import hasher

VERSION = "scale-v1"
COUNTS = {
    "products": 10000,
    "skus": 30000,
    "members": 10000,
    "orders": 100000,
    "items": 250000,
    "applications": 10000,
}
BASE = {
    "products": 4000000,
    "skus": 5000000,
    "members": 4000000,
    "orders": 6000000000,
    "items": 7000000000,
    "applications": 9000000000,
}
SERIES = [
    "轻享",
    "悦动",
    "漫游",
    "简约",
    "随行",
    "清风",
    "星野",
    "暮光",
    "晨曦",
    "城市",
    "远行",
    "归家",
    "知趣",
    "云朵",
    "山岚",
    "日常",
]
GROUPS = [0, 1, 0, 2, 1, 0, 0, 1, 1, 0, 2, 2]
CATEGORIES = ["数码配件", "日常随行", "居家用品"]


def product(i):
    family = i % 12
    title = f"{NAMES[family]} · {SERIES[i // 12 % 16]}系列 {i // 192 + 1:03d}"
    cents = 2900 + (i * 137 % 197000)
    return title, cents, GROUPS[family]


def write_rows(connection, sql, rows):
    with connection.cursor() as cursor:
        for start in range(0, len(rows), 500):
            cursor.executemany(sql, rows[start : start + 500])
            connection.commit()


def run():
    started = time.perf_counter()
    clock = datetime(2026, 11, 4, 4)
    with connect() as c, c.cursor() as q:
        q.execute("SELECT GET_LOCK('aftercare-scale-v1',0)")
        if q.fetchone()[0] != 1:
            raise RuntimeError("大规模种子已经在运行")
        # Reserve the upper bound before batching so concurrent real applications get IDs outside it.
        q.execute(
            "SELECT AUTO_INCREMENT FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='oms_order_return_apply'"
        )
        if (q.fetchone()[0] or 0) < BASE["applications"] + COUNTS["applications"]:
            q.execute("ALTER TABLE oms_order_return_apply AUTO_INCREMENT=9000010000")
        # Repair this generator's early SC1 historical rows only; other members' claims keep their IDs.
        q.execute(
            "UPDATE ai_return_item_link l JOIN oms_order_return_apply a ON a.id=l.application_id SET l.application_id=9000000000+CAST(RIGHT(a.order_sn,6) AS UNSIGNED) DIV 10 WHERE a.id BETWEEN 8000000000 AND 8000009999 AND a.order_sn LIKE 'SC1-O-%'"
        )
        q.execute(
            "UPDATE oms_order_return_apply SET id=9000000000+CAST(RIGHT(order_sn,6) AS UNSIGNED) DIV 10 WHERE id BETWEEN 8000000000 AND 8000009999 AND order_sn LIKE 'SC1-O-%'"
        )
        c.commit()
        # Refuse collisions with unrelated data in any reserved namespace.
        for table, key, prefix, field in [
            ("pms_product", "products", "SC1-P-", "product_sn"),
            ("pms_sku_stock", "skus", "SC1-S-", "sku_code"),
            ("ums_member", "members", "scale-v1-", "username"),
            ("oms_order", "orders", "SC1-O-", "order_sn"),
            ("oms_order_item", "items", "SC1-O-", "order_sn"),
            ("oms_order_return_apply", "applications", "SC1-O-", "order_sn"),
        ]:
            q.execute(
                f"SELECT count(*) FROM {table} WHERE id>=%s AND id<%s AND ({field} IS NULL OR {field} NOT LIKE %s)",
                (BASE[key], BASE[key] + COUNTS[key], prefix + "%"),
            )
            if q.fetchone()[0]:
                raise RuntimeError("预留数据范围存在其他数据：" + table)
        indexes = [
            (
                "oms_order",
                "ac_member_created",
                "member_id,delete_status,create_time,id",
            ),
            ("oms_order_item", "ac_item_order", "order_id"),
            (
                "pms_product",
                "ac_catalog_filter",
                "brand_id,delete_status,publish_status,product_category_id,id",
            ),
            ("pms_sku_stock", "ac_sku_product", "product_id"),
            ("oms_order_return_apply", "ac_return_order", "order_id"),
        ]
        for table, name, columns in indexes:
            q.execute(
                "SELECT count(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name=%s AND index_name=%s",
                (table, name),
            )
            if not q.fetchone()[0]:
                q.execute(f"CREATE INDEX {name} ON {table} ({columns})")
        products = []
        skus = []
        for i in range(COUNTS["products"]):
            title, cents, group = product(i)
            price = Decimal(cents) / 100
            products.append(
                (
                    BASE["products"] + i,
                    title,
                    f"SC1-P-{i:05d}",
                    83100 + group,
                    CATEGORIES[group],
                    price,
                )
            )
            for variant in range(3):
                s = i * 3 + variant
                skus.append(
                    (
                        BASE["skus"] + s,
                        BASE["products"] + i,
                        f"SC1-S-{s:05d}",
                        Decimal(cents + variant * 100) / 100,
                        (s * 17) % 801,
                    )
                )
        write_rows(
            c,
            "INSERT INTO pms_product(id,name,product_sn,product_category_id,product_category_name,price,brand_id,brand_name,publish_status,delete_status,product_attribute_category_id,promotion_type) VALUES(%s,%s,%s,%s,%s,%s,83099,'CC Shop',1,0,0,0) ON DUPLICATE KEY UPDATE id=id",
            products,
        )
        write_rows(
            c,
            "INSERT INTO pms_sku_stock(id,product_id,sku_code,price,stock) VALUES(%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
            skus,
        )
        write_rows(
            c,
            "INSERT INTO ums_member(id,username,nickname,status) VALUES(%s,%s,%s,1) ON DUPLICATE KEY UPDATE id=id",
            [
                (BASE["members"] + i, f"scale-v1-{i:05d}", f"模拟会员{i:05d}")
                for i in range(COUNTS["members"])
            ],
        )
        from .catalog_attributes import backfill

        backfill()
        print("catalog and members committed", flush=True)
        item_offset = 0
        for start in range(0, COUNTS["orders"], 500):
            orders = []
            items = []
            claims = []
            links = []
            for i in range(start, min(start + 500, COUNTS["orders"])):
                oid = BASE["orders"] + i
                sn = f"SC1-O-{i:06d}"
                member = 0 if i < 100 else 1 + (i - 100) % 9999
                placed = clock - timedelta(days=i % 365, hours=i % 12)
                received = placed + timedelta(hours=1) if placed < clock else clock
                state = 3 if i % 10 < 7 else (1 if i % 10 < 9 else 2)
                orders.append(
                    (
                        oid,
                        sn,
                        BASE["members"] + member,
                        state,
                        int(state == 3),
                        placed,
                        received,
                        f"scale-v1-{member:05d}",
                    )
                )
                for line in range(1 + i % 4):
                    sid = (i * 31 + line * 71) % COUNTS["skus"]
                    pid = sid // 3
                    title, cents, _ = product(pid)
                    unit = Decimal(cents + sid % 3 * 100) / 100
                    quantity = 1 + (i + line) % 4
                    paid = (unit * Decimal(100 - i % 11) / 100).quantize(Decimal(".01"))
                    iid = BASE["items"] + item_offset
                    item_offset += 1
                    items.append(
                        (
                            iid,
                            oid,
                            sn,
                            BASE["products"] + pid,
                            BASE["skus"] + sid,
                            f"SC1-S-{sid:05d}",
                            title,
                            quantity,
                            unit,
                            paid,
                        )
                    )
                    if i % 10 == 0 and line == 0:
                        aid = BASE["applications"] + i // 10
                        claims.append(
                            (
                                aid,
                                oid,
                                sn,
                                BASE["products"] + pid,
                                title,
                                quantity,
                                paid * quantity,
                                i // 10 % 4,
                                placed,
                                f"scale-v1-{member:05d}",
                            )
                        )
                        links.append((iid, aid, quantity))
            write_rows(
                c,
                "INSERT INTO oms_order(id,order_sn,member_id,status,confirm_status,create_time,receive_time,member_username,delete_status,receiver_name,receiver_phone) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,0,'模拟收件人','00000000000') ON DUPLICATE KEY UPDATE id=id",
                orders,
            )
            write_rows(
                c,
                "INSERT INTO oms_order_item(id,order_id,order_sn,product_id,product_sku_id,product_sku_code,product_name,product_quantity,product_price,real_amount) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
                items,
            )
            write_rows(
                c,
                "INSERT INTO oms_order_return_apply(id,order_id,order_sn,product_id,product_name,product_count,return_amount,status,create_time,member_username) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
                claims,
            )
            write_rows(
                c,
                "INSERT INTO ai_return_item_link(order_item_id,application_id,quantity) VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE order_item_id=order_item_id",
                links,
            )
            if start % 10000 == 0:
                print(f"orders {start + len(orders)}/{COUNTS['orders']}", flush=True)
        manifest = {
            "version": VERSION,
            "synthetic": True,
            "clock": clock.isoformat(),
            "counts": {},
            "namespaces": BASE,
        }
        for table, key in [
            ("pms_product", "products"),
            ("pms_sku_stock", "skus"),
            ("ums_member", "members"),
            ("oms_order", "orders"),
            ("oms_order_item", "items"),
            ("oms_order_return_apply", "applications"),
        ]:
            q.execute(
                f"SELECT count(*),min(id),max(id) FROM {table} WHERE id>=%s AND id<%s",
                (BASE[key], BASE[key] + COUNTS[key]),
            )
            count, first, last = q.fetchone()
            assert count == COUNTS[key], (key, count)
            manifest["counts"][key] = count
        q.execute(
            "SELECT count(*) FROM oms_order_item i LEFT JOIN oms_order o ON o.id=i.order_id LEFT JOIN pms_sku_stock s ON s.id=i.product_sku_id LEFT JOIN ums_member m ON m.id=o.member_id WHERE i.id BETWEEN %s AND %s AND (o.id IS NULL OR s.id IS NULL OR m.id IS NULL OR s.product_id<>i.product_id OR s.sku_code<>i.product_sku_code)",
            (BASE["items"], BASE["items"] + COUNTS["items"] - 1),
        )
        assert q.fetchone()[0] == 0
        q.execute(
            "SELECT count(*) FROM oms_order_return_apply a LEFT JOIN ai_return_item_link l ON l.application_id=a.id LEFT JOIN oms_order_item i ON i.id=l.order_item_id WHERE a.id BETWEEN 9000000000 AND 9000009999 AND (l.application_id IS NULL OR i.order_id<>a.order_id OR i.product_quantity<>a.product_count OR i.real_amount*i.product_quantity<>a.return_amount)"
        )
        assert q.fetchone()[0] == 0
        manifest["relation_errors"] = 0
        manifest["generator_sha256"] = hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest()
        manifest["seed_seconds"] = round(time.perf_counter() - started, 3)
        q.execute("SELECT RELEASE_LOCK('aftercare-scale-v1')")
    credentials_path = ROOT / ".runtime/accounts.json"
    credentials = (
        json.loads(credentials_path.read_text()) if credentials_path.exists() else {}
    )
    credentials.setdefault("scale-demo", secrets.token_urlsafe(20))
    credentials_path.parent.mkdir(exist_ok=True)
    credentials_path.write_text(json.dumps(credentials, indent=2))
    with db() as c:
        c.execute(
            "INSERT INTO account(name,password,role) VALUES('scale-demo',%s,'customer') ON CONFLICT DO NOTHING",
            (hasher.hash(credentials["scale-demo"]),),
        )
        c.execute(
            "INSERT INTO binding VALUES('scale-demo','mall',%s) ON CONFLICT DO NOTHING",
            (str(BASE["members"]),),
        )
    path = ROOT / "data/manifests/scale-v1.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(manifest, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    run()
