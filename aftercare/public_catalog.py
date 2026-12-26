"""Published CC Shop musical instrument catalog, curated specialty shops, studio gallery & activity seeding."""

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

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
        "note": "认证原声/电声吉他与贝斯专营店，出货前由制琴师逐台校准弦距、颈弯与八度音准",
    },
    {
        "owner": "cc_synth_studio",
        "name": "脉冲合成器与键盘实验室",
        "contact_email": "synth@ccatelier.top",
        "note": "认证舞台电钢、模拟合成器与 MIDI 控制器专营店，出货附最新固件升级与键感检测",
    },
    {
        "owner": "cc_pro_audio",
        "name": "声场录音与效果器工作室",
        "contact_email": "audio@ccatelier.top",
        "note": "认证专业音频接口、参考监听耳机、电容话筒与精品单块效果器专营店",
    },
    {
        "owner": "cc_orchestra_care",
        "name": "爱乐管弦与古典乐器行",
        "contact_email": "orchestra@ccatelier.top",
        "note": "认证手工提琴与弓弦专营店，琴码、音柱与琴弓均经专业提琴技师出厂校验",
    },
    {
        "owner": "cc_drum_percussion",
        "name": "节拍鼓房与打击乐专营",
        "contact_email": "drums@ccatelier.top",
        "note": "认证双层网面电子鼓、原声爵士鼓与手工镲片专营店，提供定制鼓皮与触发调试",
    },
    {
        "owner": "cc_gear_supply",
        "name": "弦音配件与养护补给站",
        "contact_email": "supply@ccatelier.top",
        "note": "认证原装覆膜琴弦、军工防震琴包、恒湿调湿与录音级线材补给站",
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
    """Idempotently seed all 6 CC Shop specialty stores, product ownership, and studio WebP images."""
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

        # Ensure product_image rows match current store ownership cleanly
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
            # Remove stale ownership image rows if product moved between shops
            connection.execute(
                "DELETE FROM product_image WHERE product_id=%s AND store_id<>%s",
                (product_id, store_id),
            )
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


def seed_marketplace_activity(store_ids=None):
    """Idempotently seed realistic live SW* orders, dual fulfillment records, return claims, and store tickets."""
    from .dataset import connect
    from .db import db

    if store_ids is None:
        with db() as conn:
            rows = conn.execute(
                "SELECT owner, id FROM merchant_store WHERE shop='mall' AND status='APPROVED'"
            ).fetchall()
        store_ids = {r["owner"]: str(r["id"]) for r in rows}

    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)

    def _sku_info(pid):
        row = PRODUCTS[pid]
        v = row["variants"][0]
        return {
            "product_id": pid,
            "product_name": row["name"],
            "brand": row["brand"],
            "product_sn": f"AC-PUBLIC-{pid}",
            "sku_id": pid + 100000,
            "sku_code": f"AC-PUBLIC-{pid}-01",
            "category_id": CATEGORIES[row["category"]],
            "price": Decimal(v["price_cents"]) / 100,
            "attr": json.dumps([{"key": "规格", "value": v["label"]}], ensure_ascii=False),
            "shop_owner": row["shop_owner"],
        }

    # 28 realistic live SW* orders (IDs 950001..950028, outside AC* manifest)
    # Format: (order_id, member_num, status, days_ago, delivery_company, delivery_sn,
    #          receiver_name, receiver_phone, receiver_address, note, items=[(pid, qty)],
    #          ready_entries=[(shop_owner, buyer_note)])
    seeded_orders = [
        # --- 6 Pending Shipping (1 per shop, waiting for merchant to enter tracking no) ---
        (950001, 1, 2, 1, "防震专递（待发货）", "", "林深", "13800138101", "上海市徐汇区淮海中路1288号声场工作室", "麻烦出货前调低12品弦距", [(84200, 1)], []),
        (950002, 2, 2, 1, "防震专递（待发货）", "", "周岚", "13900139202", "北京市朝阳区建国路88号现代城A座1402", "请确认升级至最新系统固件", [(84205, 1)], []),
        (950003, 3, 2, 1, "防震专递（待发货）", "", "陈默", "13700137303", "深圳市南山区科技园南区数字音频大楼8F", "需配国标三脚电源线", [(84242, 1)], []),
        (950004, 4, 2, 2, "防震专递（待发货）", "", "苏禾", "13600136404", "杭州市西湖区文三路259号星海音乐教室", "请附带松香与肩托安装说明", [(84257, 1)], []),
        (950005, 5, 2, 1, "防震专递（待发货）", "", "顾北", "13500135505", "成都市锦江区东大街下东大街段216号排练房", "大件请务必加厚护角打包", [(84263, 1)], []),
        (950006, 6, 2, 1, "防震专递（待发货）", "", "许清", "13800138606", "广州市天河区珠江新城冼村路11号2608", "请加防潮袋密封发货", [(84267, 1), (84270, 2)], []),

        # --- 6 Pending In-Store Pickup (including 2 cross-store multi-item orders!) ---
        (950007, 1, 2, 1, "到店自提", "", "林深", "13800138101", "CC Shop 体验馆自提", "周末下午到店试弹取琴", [(84214, 1), (84268, 1)], []),
        (950008, 2, 2, 2, "到店自提", "", "周岚", "13900139202", "CC Shop 体验馆自提", "自提现场核验键床手感", [(84232, 1)], []),
        (950009, 3, 2, 1, "到店自提", "", "陈默", "13700137303", "CC Shop 体验馆自提", "跨店自提：声卡+吉他线", [(84207, 1), (84269, 1)], []),
        (950010, 4, 2, 2, "到店自提", "", "苏禾", "13600136404", "CC Shop 体验馆自提", "预约提琴技师现场校码", [(84259, 1)], []),
        (950011, 5, 2, 2, "到店自提", "", "顾北", "13500135505", "CC Shop 体验馆自提", "试敲踩镲响应后装车带走", [(84265, 1)], []),
        (950012, 6, 2, 1, "到店自提", "", "许清", "13800138606", "CC Shop 体验馆自提", "顺路自提演出备用线材", [(84213, 1), (84270, 1)], []),

        # --- 6 Shipped / Ready-for-Pickup (status=2 with ai_merchant_pickup ready) ---
        (950013, 1, 2, 3, "顺丰速运（防震专递）", "SF1689204410231", "林深", "13800138101", "上海市徐汇区淮海中路1288号声场工作室", "弦距已按 2.2mm 精调", [(84215, 1)], [
            ("cc_guitar_atelier", "【顺丰速运（防震专递） · 单号 SF1689204410231】制琴师已完成 12 品 2.2mm 弦距与八度音准校准，内含 Boveda 49% 恒湿包防震发运。"),
        ]),
        (950014, 2, 2, 3, "德邦大件乐器专递", "DPK908823411209", "周岚", "13900139202", "北京市朝阳区建国路88号现代城A座1402", "重锤电钢木架防震", [(84230, 1)], [
            ("cc_synth_studio", "【德邦大件乐器专递 · 单号 DPK908823411209】已完成 88 键全键触后测试与最新固件升级，定制加厚珍珠棉与木架加固发出。"),
        ]),
        (950015, 3, 2, 2, "顺丰速运（防震专递）", "SF1689204419908", "陈默", "13700137303", "深圳市南山区科技园南区数字音频大楼8F", "混响单块加泡泡膜", [(84209, 1)], [
            ("cc_pro_audio", "【顺丰速运（防震专递） · 单号 SF1689204419908】已通电测试立体声进出与原装 9V 电源，防静电袋封装发出。"),
        ]),
        (950016, 4, 2, 3, "到店自提", "", "苏禾", "13600136404", "CC Shop 体验馆自提", "自提琴码已微调", [(84260, 1)], [
            ("cc_orchestra_care", "中提琴已完成琴码打磨、音柱定位与上松香试音，已备好存放于管弦自提柜 B04，凭单号随时可取。"),
        ]),
        (950017, 5, 2, 2, "到店自提", "", "顾北", "13500135505", "CC Shop 体验馆自提", "军鼓调音后自提", [(84264, 1)], [
            ("cc_drum_percussion", "SensiTone 钢腔军鼓已按中高频泛音平衡校好鼓皮张力并检查响弦，已备货至打击乐体验区前台。"),
        ]),
        (950018, 6, 2, 2, "到店自提", "", "许清", "13800138606", "CC Shop 体验馆自提", "备货齐后一起取", [(84202, 1), (84268, 1)], [
            ("cc_guitar_atelier", "Jazz Bass 已完成四弦八度与拾音器高度校准，已入 A08 自提架。"),
            ("cc_gear_supply", "Hercules 重力自锁支架已质检装袋，可与贝斯一并提货。"),
        ]),

        # --- 10 Completed Orders (status=3, backing realistic returns & tickets across all 6 shops) ---
        (950019, 1, 3, 6, "顺丰速运（防震专递）", "SF1689100234811", "林深", "13800138101", "上海市徐汇区淮海中路1288号声场工作室", "常规出厂校准", [(84201, 1)], [
            ("cc_guitar_atelier", "【顺丰速运（防震专递） · 单号 SF1689100234811】已完成电吉他全项质检发出。"),
        ]),
        (950020, 2, 3, 5, "顺丰速运（防震专递）", "SF1689100234922", "周岚", "13900139202", "北京市朝阳区建国路88号现代城A座1402", "请保留原厂外箱", [(84204, 1)], [
            ("cc_synth_studio", "【顺丰速运（防震专递） · 单号 SF1689100234922】KORG Minilogue XD 已核验电源与振荡器漂移后发出。"),
        ]),
        (950021, 3, 3, 7, "顺丰速运（防震专递）", "SF1689100235033", "陈默", "13700137303", "深圳市南山区科技园南区数字音频大楼8F", "混音室监听使用", [(84208, 1)], [
            ("cc_pro_audio", "【顺丰速运（防震专递） · 单号 SF1689100235033】HD 600 原厂塑封防震发货。"),
        ]),
        (950022, 4, 3, 6, "顺丰速运（防震专递）", "SF1689100235144", "苏禾", "13600136404", "杭州市西湖区文三路259号星海音乐教室", "请放好防潮袋", [(84210, 1)], [
            ("cc_orchestra_care", "【顺丰速运（防震专递） · 单号 SF1689100235144】Eastman VL200 琴码防护泡沫加固发出。"),
        ]),
        (950023, 5, 3, 8, "德邦大件乐器专递", "DPK908811223344", "顾北", "13500135505", "成都市锦江区东大街下东大街段216号排练房", "双箱防震", [(84261, 1)], [
            ("cc_drum_percussion", "【德邦大件乐器专递 · 单号 DPK908811223344】TD-17KVX2 全套鼓架与音源核对无误发出。"),
        ]),
        (950024, 6, 3, 5, "顺丰速运（防震专递）", "SF1689100235255", "许清", "13800138606", "广州市天河区珠江新城冼村路11号2608", "民谣换弦备用", [(84212, 1)], [
            ("cc_gear_supply", "【顺丰速运（防震专递） · 单号 SF1689100235255】原装防伪码套装已发。"),
        ]),
        (950025, 1, 3, 9, "到店自提", "", "林深", "13800138101", "CC Shop 体验馆自提", "自提古典吉他", [(84203, 1)], [
            ("cc_guitar_atelier", "Cordoba C7 CD 已在门店完成验货签收。"),
        ]),
        (950026, 3, 3, 10, "顺丰速运（防震专递）", "SF1689100235366", "陈默", "13700137303", "深圳市南山区科技园南区数字音频大楼8F", "录音棚移动录唱", [(84243, 1)], [
            ("cc_pro_audio", "【顺丰速运（防震专递） · 单号 SF1689100235366】RME Babyface Pro FS 德产原盒发出。"),
        ]),
        (950027, 2, 3, 11, "顺丰速运（防震专递）", "SF1689100235477", "周岚", "13900139202", "北京市朝阳区建国路88号现代城A座1402", "编曲桌面键盘", [(84206, 1)], [
            ("cc_synth_studio", "【顺丰速运（防震专递） · 单号 SF1689100235477】Launchkey 37 MK4 已发出。"),
        ]),
        (950028, 5, 3, 12, "德邦大件乐器专递", "DPK908811229988", "顾北", "13500135505", "成都市锦江区东大街下东大街段216号排练房", "静音练习电鼓", [(84211, 1)], [
            ("cc_drum_percussion", "【德邦大件乐器专递 · 单号 DPK908811229988】TD-07DMK 已发出。"),
        ]),
    ]

    item_id_by_order_product = {}
    with connect() as mall, mall.cursor() as cur:
        next_item_id = 951001
        for (
            order_id,
            member_num,
            status,
            days_ago,
            delivery_company,
            delivery_sn,
            r_name,
            r_phone,
            r_addr,
            note,
            items,
            ready_entries,
        ) in seeded_orders:
            order_sn = f"SW20261213{order_id - 950000:04d}"
            created_at = now - timedelta(days=days_ago, hours=(order_id % 7))
            receive_at = (created_at + timedelta(days=2)) if status == 3 else None
            total = Decimal("0.00")
            resolved_items = []
            for pid, qty in items:
                info = _sku_info(pid)
                total += info["price"] * qty
                resolved_items.append((next_item_id, info, qty))
                item_id_by_order_product[(order_id, pid)] = next_item_id
                next_item_id += 1

            cur.execute(
                """INSERT INTO oms_order(
                       id, member_id, order_sn, create_time, member_username,
                       total_amount, pay_amount, freight_amount, promotion_amount,
                       integration_amount, coupon_amount, discount_amount,
                       pay_type, source_type, status, order_type,
                       delivery_company, delivery_sn, auto_confirm_day,
                       receiver_name, receiver_phone, receiver_province,
                       receiver_detail_address, note, confirm_status, delete_status,
                       payment_time, receive_time
                   ) VALUES (
                       %s, %s, %s, %s, %s,
                       %s, %s, 0.00, 0.00,
                       0.00, 0.00, 0.00,
                       2, 1, %s, 0,
                       %s, %s, 15,
                       %s, %s, %s,
                       %s, %s, %s, 0,
                       %s, %s
                   ) ON DUPLICATE KEY UPDATE
                       delivery_company=VALUES(delivery_company),
                       delivery_sn=VALUES(delivery_sn),
                       receiver_name=VALUES(receiver_name),
                       receiver_phone=VALUES(receiver_phone),
                       receiver_detail_address=VALUES(receiver_detail_address),
                       receiver_province=VALUES(receiver_province)""",
                (
                    order_id,
                    81000 + member_num,
                    order_sn,
                    created_at,
                    f"aftercare_demo{member_num}",
                    total,
                    total,
                    status,
                    delivery_company,
                    delivery_sn or None,
                    r_name,
                    r_phone,
                    note[:32],
                    r_addr,
                    f"seed-activity-{order_id}",
                    1 if status == 3 else 0,
                    created_at,
                    receive_at,
                ),
            )
            for item_id, info, qty in resolved_items:
                cur.execute(
                    """INSERT INTO oms_order_item(
                           id, order_id, order_sn, product_id, product_name, product_brand,
                           product_sn, product_price, product_quantity, product_sku_id,
                           product_sku_code, product_category_id, promotion_amount,
                           coupon_amount, integration_amount, real_amount, product_attr
                       ) VALUES (
                           %s, %s, %s, %s, %s, %s,
                           %s, %s, %s, %s,
                           %s, %s, 0.00,
                           0.00, 0.00, %s, %s
                       ) ON DUPLICATE KEY UPDATE product_name=VALUES(product_name)""",
                    (
                        item_id,
                        order_id,
                        order_sn,
                        info["product_id"],
                        info["product_name"],
                        info["brand"],
                        info["product_sn"],
                        info["price"],
                        qty,
                        info["sku_id"],
                        info["sku_code"],
                        info["category_id"],
                        info["price"],
                        info["attr"],
                    ),
                )
            for shop_owner, ready_note in ready_entries:
                sid = store_ids.get(shop_owner)
                if not sid:
                    continue
                op_id = str(uuid5(NAMESPACE_URL, f"ccshop-pickup-{order_id}-{shop_owner}"))
                ready_at = created_at + timedelta(hours=5)
                cur.execute(
                    """INSERT INTO ai_merchant_pickup(order_id, store_id, operation_id, actor, buyer_note, ready_at)
                       VALUES(%s, %s, %s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE buyer_note=VALUES(buyer_note)""",
                    (order_id, sid, op_id, shop_owner, ready_note[:300], ready_at),
                )

        # --- 10 Realistic Return Applications (IDs 750001..750010) across all 6 shops ---
        # status: 0=待商家审核 (6条，每店1条), 1=退货中待确认收货 (2条), 2=已完成 (2条)
        seeded_returns = [
            (
                750001, 950019, 84201, 1, 0, 2,
                "性能故障/打品异响",
                "收到后试弹发现第 14–17 品高把位有明显打品杂音，且三弦 12 品泛音八度偏高，怀疑琴颈微拱或品丝不平，申请质保退货。",
                None, None, None,
            ),
            (
                750002, 950020, 84204, 2, 0, 1,
                "七天无理由退货",
                "在家试弹约两小时觉得模拟合成器调制上手门槛偏高，已恢复原厂音色、包装盒与附件完整且未激活附赠软件序列号，申请七天无理由退货。",
                None, None, None,
            ),
            (
                750003, 950021, 84208, 3, 0, 2,
                "硬件故障/右声道断音",
                "连接声卡监听时右声道偶发电流声与断音，排查过两台音频接口并重新插拔双边可换线依然复现，申请质量问题退货。",
                None, None, None,
            ),
            (
                750004, 950022, 84210, 4, 0, 2,
                "外观与音色不符预期",
                "试拉半小时感觉低音弦偏闷且弓毛已打上随箱松香，想退货换购更高阶的欧料独奏小提琴，琴身无划痕。",
                None, None, None,
            ),
            (
                750005, 950023, 84261, 5, 0, 3,
                "触发器异常/漏触发",
                "PDX-12 网面军鼓滚奏时边缘拾音区域偶发漏触发，尝试恢复音源出厂灵敏度曲线后仍存在偶发丢音，申请退换处理。",
                None, None, None,
            ),
            (
                750006, 950024, 84212, 6, 0, 1,
                "七天无理由退货",
                "已经拆开琴弦密封包装并上到民谣吉他上试弹了一天，觉得 012 规格手感偏硬按不动，希望退回整套琴弦与变调夹套装。",
                None, None, None,
            ),
            (
                750007, 950025, 84203, 1, 1, 4,
                "琴桥漆面细微瑕疵",
                "收货检查发现琴桥右下角有一处约 3mm 漆面气泡，已与木鸣工坊确认寄回原箱退货，顺丰单号 SF168999001122 已寄出。",
                "cc_guitar_atelier", "核实为原厂漆面微瑕，同意免运费退货，待工坊收货复检后全额原路退款。", None,
            ),
            (
                750008, 950026, 84243, 3, 1, 5,
                "七天无理由退货",
                "工作室决定改上 8 通道机架声卡，本机仅通电核验外箱及配件齐全，序列号未注册，已按商家指引顺丰保价寄回。",
                "cc_pro_audio", "确认包装及原厂铝箱完整未注册，同意七天无理由退货，签收验机无误即刻退款。", None,
            ),
            (
                750009, 950027, 84206, 2, 2, 7,
                "换购 61 键版本",
                "37 键桌面演奏音域偏窄，原封未拆配件齐全退回后改下单 61 键编曲键盘。",
                "cc_synth_studio", "审核通过七天无理由退货，确认未激活捆绑软件。", "已验收原箱与硬件完好，全额退款完成。",
            ),
            (
                750010, 950028, 84211, 5, 2, 8,
                "升级高阶网面电鼓",
                "收货未拆大箱，决定直接一步到位升级 TD-17KVX2，申请原箱退回。",
                "cc_drum_percussion", "未拆封原箱支持无理由退货。", "仓库已签收原封双箱，退款已原路退回。",
            ),
        ]

        for (
            claim_id,
            order_id,
            pid,
            member_num,
            r_status,
            days_ago,
            reason,
            desc,
            handle_man,
            handle_note,
            receive_note,
        ) in seeded_returns:
            info = _sku_info(pid)
            order_sn = f"SW20261213{order_id - 950000:04d}"
            created_at = now - timedelta(days=days_ago, hours=2)
            handle_time = (created_at + timedelta(hours=3)) if r_status >= 1 else None
            receive_time = (created_at + timedelta(days=2)) if r_status == 2 else None
            cur.execute(
                """INSERT INTO oms_order_return_apply(
                       id, order_id, product_id, order_sn, create_time, member_username,
                       return_amount, return_name, return_phone, status, handle_time,
                       product_name, product_brand, product_attr, product_count,
                       product_price, product_real_price, reason, description,
                       handle_note, handle_man, receive_man, receive_time, receive_note
                   ) VALUES (
                       %s, %s, %s, %s, %s, %s,
                       %s, %s, %s, %s, %s,
                       %s, %s, %s, 1,
                       %s, %s, %s, %s,
                       %s, %s, %s, %s, %s
                   ) ON DUPLICATE KEY UPDATE
                       reason=VALUES(reason), description=VALUES(description)""",
                (
                    claim_id,
                    order_id,
                    pid,
                    order_sn,
                    created_at,
                    f"aftercare_demo{member_num}",
                    info["price"],
                    f"乐手demo{member_num}",
                    f"13800138{member_num:03d}",
                    r_status,
                    handle_time,
                    info["product_name"],
                    info["brand"],
                    info["attr"],
                    info["price"],
                    info["price"],
                    reason,
                    desc,
                    handle_note,
                    handle_man,
                    handle_man if r_status == 2 else None,
                    receive_time,
                    receive_note,
                ),
            )
            item_id = item_id_by_order_product.get((order_id, pid))
            if item_id:
                cur.execute(
                    """INSERT INTO ai_return_item_link(order_item_id, application_id, quantity)
                       VALUES(%s, %s, 1)
                       ON DUPLICATE KEY UPDATE application_id=VALUES(application_id)""",
                    (item_id, claim_id),
                )
        mall.commit()

    # --- 10 Realistic Store-Linked Customer Tickets in Postgres across all 6 specialty shops ---
    seeded_tickets = [
        (
            "tkt-guitar-01", "demo1", "REPAIR", "OPEN", (950001, 84200),
            "Martin D-18 冬季暖气房湿度偏低，琴颈微拱需要调节钢筋吗？",
            {"order_sn": "SW202612130001", "product": "Martin D-18", "humidity": "28% RH"},
            [
                ("demo1", "customer", "老师您好，我这边的 Martin D-18 放在北方暖气房里，最近湿度表只有 28%，感觉 12 品弦距比刚收到时略高了一点。请问应该先加湿几天再看，还是需要立刻微调琴颈钢筋？"),
            ],
        ),
        (
            "tkt-guitar-02", "demo6", "DELIVERY", "IN_REVIEW", (950018, 84202),
            "Jazz Bass 跨店自提预约：周末下午 3 点可否现场微调拾音器平衡？",
            {"order_sn": "SW202612130018", "product": "Fender Player II Jazz Bass"},
            [
                ("demo6", "customer", "您好，我看订单里贝斯和支架都已经显示备货完成，周六下午 3 点过去体验馆自提，能顺便请制琴师帮我试听一下琴桥/琴颈拾音器高度平衡吗？"),
                ("cc_guitar_atelier", "operator", "您好！周六下午制琴师在馆值班，已为您预留 15:00 的试音室，到店报订单尾号 0018 即可现场微调弦距与拾音器高度。"),
            ],
        ),
        (
            "tkt-synth-01", "demo2", "REPAIR", "OPEN", (950014, 84230),
            "Roland FP-90X 连接 Logic Pro 录 MIDI 时延音踏板极性反向求助",
            {"order_sn": "SW202612130014", "product": "Roland FP-90X"},
            [
                ("demo2", "customer", "您好，FP-90X 刚签收手感非常棒！不过接上我原有的第三方延音踏板后，踩下去反而是断音、松开才是延音，请问琴身菜单里能切换踏板极性吗？"),
            ],
        ),
        (
            "tkt-synth-02", "demo2", "GENERAL", "RESOLVED", (950008, 84232),
            "Yamaha CP88 到店自提是否附带原厂 FC3A 半踏板与防尘罩？",
            {"order_sn": "SW202612130008", "product": "Yamaha CP88"},
            [
                ("demo2", "customer", "请问自提这台 CP88 标配里包含 FC3A 延音踏板吗？我需要自己另带琴包去装车吗？"),
                ("cc_synth_studio", "operator", "您好，原厂包装内已标配 FC3A 半踏板与电源线。88 键全实木琴身自重约 18.6kg，建议后排座椅放倒搬运，门店可协助您搬至地库装车。"),
            ],
        ),
        (
            "tkt-audio-01", "demo3", "REPAIR", "OPEN", (950026, 84243),
            "RME Babyface Pro FS 在 macOS Sequoia 下 TotalMix FX 识别异常",
            {"order_sn": "SW202612130026", "product": "RME Babyface Pro FS", "os": "macOS 15"},
            [
                ("demo3", "customer", "声场工作室您好，Babyface Pro FS 插在 M3 MacBook Pro 上系统设置里能看到设备，但 TotalMix FX 界面显示离线，请问是否需要开启 DriverKit 后台权限或升级固件？"),
            ],
        ),
        (
            "tkt-audio-02", "demo3", "EXCHANGE", "OPEN", (950003, 84242),
            "Apollo Twin X Duo 下单前确认：雷电 3 线材是否需要额外自购？",
            {"order_sn": "SW202612130003", "product": "Universal Audio Apollo Twin X Duo"},
            [
                ("demo3", "customer", "刚拍了 Apollo Twin X Duo 准备今天发防震专递，突然想起 UA 原厂盒子里好像不含雷电 3 数据线？如果不含麻烦告诉我推荐规格，我顺手补拍一根。"),
            ],
        ),
        (
            "tkt-orchestra-01", "demo4", "REPAIR", "OPEN", (950022, 84210),
            "Eastman VL200 运到后琴码略微向指板倾斜 2mm，能否指导归位？",
            {"order_sn": "SW202612130022", "product": "Eastman VL200"},
            [
                ("demo4", "customer", "您好，小提琴音色很通透，但拆开海绵后发现调完音琴码顶部稍微往指板方向前倾了大概 2 毫米，担心直接掰会倒码，请问微调时应该先松弦吗？"),
            ],
        ),
        (
            "tkt-orchestra-02", "demo4", "DELIVERY", "IN_REVIEW", (950010, 84259),
            "Eastman VC200 4/4 大提琴自提预约及车内防震咨询",
            {"order_sn": "SW202612130010", "product": "Eastman VC200"},
            [
                ("demo4", "customer", "老师您好，我订的 4/4 大提琴套装周末自提，请问配的轻体硬箱普通家用轿车后座能斜放进去吗？"),
            ],
        ),
        (
            "tkt-drum-01", "demo5", "REPAIR", "OPEN", (950023, 84261),
            "Roland TD-17KVX2 蓝牙 MIDI 连接 iPad 鼓谱 App 偶发延迟咨询",
            {"order_sn": "SW202612130023", "product": "Roland TD-17KVX2"},
            [
                ("demo5", "customer", "您好，TD-17 音源连蓝牙伴奏很顺畅，但连 iPad 录 MIDI 分轨时感觉有轻微延迟，想问一下录分轨是不是必须走 USB Audio/MIDI 线并切换 Vendor 驱动模式？"),
            ],
        ),
        (
            "tkt-supply-01", "demo6", "GENERAL", "OPEN", (950006, 84267),
            "Mono Vertigo Ultra 琴包底部橡胶防震块能稳妥放下 Gibson Les Paul 吗？",
            {"order_sn": "SW202612130006", "product": "Mono Vertigo Ultra"},
            [
                ("demo6", "customer", "您好，刚下单了 Vertigo Ultra 电吉他包，想确认下大倾角琴头的 Gibson Les Paul 放进去后颈托会不会顶到背带扣或悬空？"),
            ],
        ),
    ]

    with db() as conn:
        for idx, (slug, owner, category, t_status, order_prod, subject, facts, messages) in enumerate(seeded_tickets):
            tid = uuid5(NAMESPACE_URL, f"ccshop-ticket-{slug}")
            item_ref = str(item_id_by_order_product.get(order_prod, "")) or None
            created = datetime.now(timezone.utc) - timedelta(hours=6 + idx * 5)
            conn.execute(
                """INSERT INTO ticket(id, owner, shop, subject, facts, status, note, created, category, item, version, updated)
                   VALUES(%s, %s, 'mall', %s, %s::jsonb, %s, '', %s, %s, %s, 1, %s)
                   ON CONFLICT (id) DO NOTHING""",
                (tid, owner, subject, json.dumps(facts, ensure_ascii=False), t_status, created, category, item_ref, created),
            )
            for m_idx, (author, role, body) in enumerate(messages):
                mkey = uuid5(NAMESPACE_URL, f"ccshop-ticket-msg-{slug}-{m_idx}")
                m_created = created + timedelta(minutes=m_idx * 45)
                conn.execute(
                    """INSERT INTO ticket_message(ticket, message_key, author, role, body, created)
                       VALUES(%s, %s, %s, %s, %s, %s)
                       ON CONFLICT (ticket, message_key) DO NOTHING""",
                    (tid, mkey, author, role, body, m_created),
                )

    from .shipping import seed_shipping_data
    from .reviews import backfill_store_pickups_and_seed_reviews
    seed_shipping_data()
    backfill_store_pickups_and_seed_reviews()
    return {
        "orders": len(seeded_orders),
        "returns": len(seeded_returns),
        "tickets": len(seeded_tickets),
    }
