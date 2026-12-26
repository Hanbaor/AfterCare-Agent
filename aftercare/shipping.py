"""CC Shop Shipping & Logistics: saved buyer addresses, freight calculation, and shipment tracking timelines."""

import threading
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from .auth import session
from .db import db
from .merchants import merchant_backend
from .time_format import utc_text


def merchant_session(s=Depends(session)):
    if s["role"] != 'merchant':
        raise HTTPException(403, '仅限认证商家账号操作')
    return s

router = APIRouter(prefix="/api/shipping")

STANDARD_FREE_THRESHOLD_CENTS = 29900
STANDARD_FEE_CENTS = 1500
CRATE_FREE_THRESHOLD_CENTS = 500000
CRATE_FEE_CENTS = 3800

_SHIPPING_TABLES_LOCK = threading.Lock()
_SHIPPING_TABLES_READY = False
def _client_ip(request: Request) -> str:
    from .rate_limit import client_ip
    return client_ip(request)


def _enforce_amap_rate_limit(request: Request, bucket: str, limit: int, window_seconds: float = 60.0) -> None:
    from .rate_limit import enforce_rate_limit
    enforce_rate_limit(
        request,
        "amap_" + bucket,
        limit,
        window_seconds=window_seconds,
        detail="高德地图查询过于频繁，请稍后再试",
    )


def reset_amap_rate_limits() -> None:
    """Clear in-memory rate limit buckets (primarily for tests)."""
    from .rate_limit import reset_rate_limits
    reset_rate_limits("amap_")


def ensure_shipping_tables():
    global _SHIPPING_TABLES_READY
    if _SHIPPING_TABLES_READY:
        return
    with _SHIPPING_TABLES_LOCK:
        if _SHIPPING_TABLES_READY:
            return
        with db() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS shipping_address (
                       id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                       owner TEXT NOT NULL REFERENCES account(name) ON DELETE CASCADE,
                       label TEXT NOT NULL DEFAULT '常用',
                       receiver_name TEXT NOT NULL,
                       receiver_phone TEXT NOT NULL,
                       province TEXT NOT NULL DEFAULT '',
                       city TEXT NOT NULL DEFAULT '',
                       district TEXT NOT NULL DEFAULT '',
                       detail TEXT NOT NULL,
                       is_default BOOLEAN NOT NULL DEFAULT false,
                       created TIMESTAMPTZ NOT NULL DEFAULT now()
                   )"""
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS shipping_address_owner_idx "
                "ON shipping_address(owner, is_default DESC, created DESC)"
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS shipment_event (
                       id BIGSERIAL PRIMARY KEY,
                       order_id BIGINT NOT NULL,
                       store_id TEXT,
                       carrier TEXT NOT NULL DEFAULT '',
                       tracking_no TEXT NOT NULL DEFAULT '',
                       stage TEXT NOT NULL,
                       location TEXT NOT NULL DEFAULT '',
                       description TEXT NOT NULL,
                       created TIMESTAMPTZ NOT NULL DEFAULT now()
                   )"""
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS shipment_event_order_idx "
                "ON shipment_event(order_id, created ASC, id ASC)"
            )
        _SHIPPING_TABLES_READY = True


def calculate_freight_cents(method: str, subtotal_cents: int) -> int:
    if method == "pickup":
        return 0
    if method == "pro_wooden_crate":
        return 0 if subtotal_cents >= CRATE_FREE_THRESHOLD_CENTS else CRATE_FEE_CENTS
    return 0 if subtotal_cents >= STANDARD_FREE_THRESHOLD_CENTS else STANDARD_FEE_CENTS


def shipping_options(subtotal_cents: int):
    std_fee = calculate_freight_cents("standard_express", subtotal_cents)
    crate_fee = calculate_freight_cents("pro_wooden_crate", subtotal_cents)
    return [
        {
            "id": "standard_express",
            "mode": "shipping",
            "name": "顺丰标准防震专递",
            "carrier_hint": "顺丰速运（防震专递）",
            "fee_cents": std_fee,
            "free_over_cents": STANDARD_FREE_THRESHOLD_CENTS,
            "eta": "预计 2–3 天送达",
            "note": "满 ¥299 免运费 · 双层气泡加固包装",
        },
        {
            "id": "pro_wooden_crate",
            "mode": "shipping",
            "name": "大件乐器木架专运",
            "carrier_hint": "德邦大件乐器专递",
            "fee_cents": crate_fee,
            "free_over_cents": CRATE_FREE_THRESHOLD_CENTS,
            "eta": "预计 2–4 天送达",
            "note": "满 ¥5,000 免运费 · 木架护角 + 恒湿保护 + 全额保价",
        },
        {
            "id": "pickup",
            "mode": "pickup",
            "name": "合作乐器行到店自提",
            "carrier_hint": "到店自提",
            "fee_cents": 0,
            "free_over_cents": 0,
            "eta": "备货后随时可取",
            "note": "免运费 · 支持到店现场试音验收",
        },
    ]


def record_shipment_event(
    order_id: int,
    stage: str,
    description: str,
    *,
    store_id: str | None = None,
    carrier: str = "",
    tracking_no: str = "",
    location: str = "",
):
    ensure_shipping_tables()
    with db() as conn:
        conn.execute(
            """INSERT INTO shipment_event(order_id, store_id, carrier, tracking_no, stage, location, description)
               VALUES(%s, %s, %s, %s, %s, %s, %s)""",
            (order_id, store_id, carrier[:64], tracking_no[:64], stage[:32], location[:64], description[:300]),
        )


def _format_address(row):
    detail = (row["detail"] or "").strip()
    prefix_parts: list[str] = []
    for seg in (row["province"], row["city"], row["district"]):
        s = (seg or "").strip()
        if not s:
            continue
        if prefix_parts and prefix_parts[-1] == s:
            continue
        if s in detail[:18]:
            continue
        prefix_parts.append(s)
    full = "".join(prefix_parts) + detail
    # Collapse accidental duplicated leading municipality like "上海市上海市..."
    for dup in ("北京市", "上海市", "天津市", "重庆市"):
        if full.startswith(dup + dup):
            full = full[len(dup):]
    return {
        "id": str(row["id"]),
        "label": row["label"],
        "receiver_name": row["receiver_name"],
        "receiver_phone": row["receiver_phone"],
        "province": row["province"],
        "city": row["city"],
        "district": row["district"],
        "detail": row["detail"],
        "full_address": full,
        "is_default": bool(row["is_default"]),
    }


class AddressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(default="常用", max_length=20)
    receiver_name: str = Field(min_length=1, max_length=60)
    receiver_phone: str = Field(min_length=6, max_length=32)
    province: str = Field(default="", max_length=32)
    city: str = Field(default="", max_length=32)
    district: str = Field(default="", max_length=32)
    detail: str = Field(min_length=2, max_length=160)
    is_default: bool = True


class TrackingEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage: str = Field(pattern="^(PACKED|PICKED_UP|IN_TRANSIT|OUT_FOR_DELIVERY)$")
    location: str = Field(default="", max_length=64)
    description: str = Field(min_length=2, max_length=240)


@router.get("/quote")
def get_shipping_quote(subtotal_cents: int = Query(default=0, ge=0, le=1000000000)):
    return {"options": shipping_options(subtotal_cents)}


@router.get("/addresses")
def list_addresses(s=Depends(session)):
    ensure_shipping_tables()
    with db() as conn:
        rows = conn.execute(
            """SELECT id, label, receiver_name, receiver_phone, province, city, district, detail, is_default
               FROM shipping_address WHERE owner=%s
               ORDER BY is_default DESC, created DESC LIMIT 20""",
            (s["owner"],),
        ).fetchall()
    return {"items": [_format_address(r) for r in rows]}


@router.post("/addresses", status_code=201)
def create_address(body: AddressCreate, s=Depends(session)):
    ensure_shipping_tables()
    with db() as conn:
        existing_cnt = conn.execute(
            "SELECT count(*) AS n FROM shipping_address WHERE owner=%s", (s["owner"],)
        ).fetchone()["n"]
        if existing_cnt >= 15:
            raise HTTPException(409, "最多可保存 15 个常用收货地址")
        make_default = body.is_default or existing_cnt == 0
        if make_default:
            conn.execute(
                "UPDATE shipping_address SET is_default=false WHERE owner=%s", (s["owner"],)
            )
        row = conn.execute(
            """INSERT INTO shipping_address(
                   owner, label, receiver_name, receiver_phone,
                   province, city, district, detail, is_default
               ) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
               RETURNING id, label, receiver_name, receiver_phone, province, city, district, detail, is_default""",
            (
                s["owner"],
                body.label.strip() or "常用",
                body.receiver_name.strip(),
                body.receiver_phone.strip(),
                body.province.strip(),
                body.city.strip(),
                body.district.strip(),
                body.detail.strip(),
                make_default,
            ),
        ).fetchone()
    return _format_address(row)


@router.post("/addresses/{addr_id}/default")
def set_default_address(addr_id: UUID, s=Depends(session)):
    ensure_shipping_tables()
    with db() as conn:
        found = conn.execute(
            "SELECT id FROM shipping_address WHERE id=%s AND owner=%s", (addr_id, s["owner"])
        ).fetchone()
        if not found:
            raise HTTPException(404, "没有找到该收货地址")
        conn.execute("UPDATE shipping_address SET is_default=false WHERE owner=%s", (s["owner"],))
        conn.execute("UPDATE shipping_address SET is_default=true WHERE id=%s", (addr_id,))
    return {"ok": True, "id": str(addr_id)}


@router.delete("/addresses/{addr_id}")
@router.post("/addresses/{addr_id}/delete")
def delete_address(addr_id: UUID, s=Depends(session)):
    ensure_shipping_tables()
    with db() as conn:
        deleted = conn.execute(
            "DELETE FROM shipping_address WHERE id=%s AND owner=%s RETURNING is_default",
            (addr_id, s["owner"]),
        ).fetchone()
        if not deleted:
            raise HTTPException(404, "没有找到该收货地址")
        if deleted["is_default"]:
            nxt = conn.execute(
                "SELECT id FROM shipping_address WHERE owner=%s ORDER BY created DESC LIMIT 1",
                (s["owner"],),
            ).fetchone()
            if nxt:
                conn.execute("UPDATE shipping_address SET is_default=true WHERE id=%s", (nxt["id"],))
    return {"ok": True}


def _build_tracking_payload(order_data: dict):
    ensure_shipping_tables()
    oid = int(order_data["order_ref"])
    raw_status = int(order_data.get("raw_status") or 0)
    delivery_company = order_data.get("delivery_company") or ""
    delivery_sn = order_data.get("delivery_sn") or ""
    r_name = order_data.get("receiver_name") or ""
    r_phone = order_data.get("receiver_phone") or ""
    r_addr = order_data.get("receiver_detail_address") or ""
    create_time = order_data.get("create_time")
    receive_time = order_data.get("receive_time")
    is_pickup = bool(order_data.get("pickup")) or delivery_company == "到店自提"

    with db() as conn:
        ev_rows = conn.execute(
            """SELECT id, carrier, tracking_no, stage, location, description, created
               FROM shipment_event WHERE order_id=%s ORDER BY created ASC, id ASC""",
            (oid,),
        ).fetchall()
    events = [
        {
            "id": int(e["id"]),
            "carrier": e["carrier"],
            "tracking_no": e["tracking_no"],
            "stage": e["stage"],
            "location": e["location"],
            "description": e["description"],
            "created_at": utc_text(e["created"]),
        }
        for e in ev_rows
    ]
    if not events and not is_pickup:
        events.append(
            {
                "id": 0,
                "carrier": delivery_company,
                "tracking_no": delivery_sn,
                "stage": "ORDER_PLACED",
                "location": "CC Shop",
                "description": "订单已确认，等待合作乐器行出库质检并交寄承运商",
                "created_at": create_time,
            }
        )
        if delivery_sn:
            events.append(
                {
                    "id": 1,
                    "carrier": delivery_company,
                    "tracking_no": delivery_sn,
                    "stage": "PICKED_UP",
                    "location": "乐器行发货仓",
                    "description": f"已交寄 {delivery_company}（单号 {delivery_sn}）",
                    "created_at": create_time,
                }
            )
        if raw_status == 3:
            events.append(
                {
                    "id": 2,
                    "carrier": delivery_company,
                    "tracking_no": delivery_sn,
                    "stage": "DELIVERED",
                    "location": r_addr or "收货地址",
                    "description": "包裹已签收确认",
                    "created_at": receive_time or create_time,
                }
            )

    current_stage = events[-1]["stage"] if events else ("DELIVERED" if raw_status == 3 else "ORDER_PLACED")
    return {
        "order_ref": str(oid),
        "order_sn": order_data.get("order_sn") or "",
        "raw_status": raw_status,
        "fulfillment_mode": "pickup" if is_pickup else "shipping",
        "carrier": delivery_company,
        "tracking_no": delivery_sn,
        "freight_cents": int(order_data.get("freight_cents") or 0),
        "receiver_name": r_name,
        "receiver_phone": r_phone,
        "receiver_address": r_addr,
        "current_stage": current_stage,
        "events": events,
    }


@router.get("/orders/{ref}/tracking")
def get_order_tracking(ref: int, s=Depends(session)):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到订单")
    if s["role"] == "customer":
        with db() as conn:
            bind = conn.execute(
                "SELECT member FROM binding WHERE owner=%s AND shop='mall'", (s["owner"],)
            ).fetchone()
        if not bind:
            raise HTTPException(404, "没有找到本人的订单")
        order_data = merchant_backend("buyer", "buyer_order", {"member": int(bind["member"]), "id": ref})
    elif s["role"] == "merchant":
        order_data = merchant_backend(s["owner"], "order", {"id": ref})
    else:
        raise HTTPException(403, "无权查看物流轨迹")
    return _build_tracking_payload(order_data)


@router.post("/merchant/orders/{ref}/tracking", status_code=201)
def add_merchant_tracking_event(ref: int, body: TrackingEventCreate, s=Depends(merchant_session)):
    if not 0 < ref <= 9223372036854775807:
        raise HTTPException(404, "没有找到本店订单")
    order_data = merchant_backend(s["owner"], "order", {"id": ref})
    if order_data.get("pickup"):
        raise HTTPException(409, "到店自提订单无需录入快递轨迹")
    record_shipment_event(
        ref,
        body.stage,
        body.description.strip(),
        carrier=order_data.get("delivery_company") or "",
        tracking_no=order_data.get("delivery_sn") or "",
        location=body.location.strip(),
    )
    return _build_tracking_payload(order_data)




@router.get("/stores")
def list_pickup_stores():
    """Return all approved specialty shops with real pickup address, coordinates, hours, and Amap navigation link."""
    from .amap import store_location_info

    with db() as conn:
        rows = conn.execute(
            """SELECT s.id, s.owner, s.name, s.note,
                      COALESCE(s.pickup_address,'') AS pickup_address,
                      COALESCE(s.pickup_city,'') AS pickup_city,
                      COALESCE(s.pickup_location,'') AS pickup_location,
                      COALESCE(s.pickup_hours,'') AS pickup_hours,
                      COALESCE(s.pickup_phone,'') AS pickup_phone
               FROM merchant_store s JOIN account a ON a.name=s.owner
               WHERE s.shop='mall' AND s.status='APPROVED' AND a.active
               ORDER BY s.created ASC"""
        ).fetchall()
    items = []
    for r in rows:
        loc = store_location_info(r["owner"], r["name"], db_row=r)
        items.append(
            {
                "store_id": str(r["id"]),
                "owner": r["owner"],
                "name": r["name"],
                "city": loc["city"],
                "address": loc["address"],
                "location": loc["location"],
                "hours": loc["hours"],
                "phone": loc["phone"],
                "amap_nav_url": loc["amap_nav_url"],
            }
        )
    return {"items": items}


@router.get("/amap/suggest")
def amap_address_suggest(
    request: Request,
    q: str = Query(default="", max_length=80),
    city: str = Query(default="", max_length=32),
):
    from .amap import suggest_addresses

    _enforce_amap_rate_limit(request, "suggest", limit=30)
    return {"items": suggest_addresses(q, city)}


@router.get("/amap/route")
def amap_store_route(
    request: Request,
    origin: str = Query(min_length=2, max_length=120),
    store_id: UUID | None = None,
    owner: str = Query(default="", max_length=64),
    mode: str = Query(default="driving", pattern="^(driving|transit|walking)$"),
):
    from .amap import plan_route, store_location_info

    _enforce_amap_rate_limit(request, "route", limit=15)
    store_owner = owner.strip()
    store_name = ""
    if store_id:
        with db() as conn:
            row = conn.execute(
                "SELECT owner, name, COALESCE(pickup_address,'') AS pickup_address, COALESCE(pickup_city,'') AS pickup_city, COALESCE(pickup_location,'') AS pickup_location, COALESCE(pickup_hours,'') AS pickup_hours, COALESCE(pickup_phone,'') AS pickup_phone FROM merchant_store WHERE id=%s AND status='APPROVED'",
                (store_id,),
            ).fetchone()
        if row:
            store_owner = row["owner"]
            store_name = row["name"]
    loc = store_location_info(store_owner, store_name, db_row=row if store_id else None)
    return plan_route(origin, loc, mode=mode)


@router.get("/amap/eta")
def amap_delivery_eta(
    request: Request,
    address: str = Query(min_length=2, max_length=160),
    store_id: UUID | None = None,
    owner: str = Query(default="", max_length=64),
):
    from .amap import estimate_delivery_eta, store_location_info

    _enforce_amap_rate_limit(request, "eta", limit=15)
    store_owner = owner.strip()
    store_name = ""
    if store_id:
        with db() as conn:
            row = conn.execute(
                "SELECT owner, name, COALESCE(pickup_address,'') AS pickup_address, COALESCE(pickup_city,'') AS pickup_city, COALESCE(pickup_location,'') AS pickup_location, COALESCE(pickup_hours,'') AS pickup_hours, COALESCE(pickup_phone,'') AS pickup_phone FROM merchant_store WHERE id=%s AND status='APPROVED'",
                (store_id,),
            ).fetchone()
        if row:
            store_owner = row["owner"]
            store_name = row["name"]
    loc = store_location_info(store_owner, store_name, db_row=row if store_id else None)
    return estimate_delivery_eta(address, loc)


def seed_shipping_data():
    """Idempotently seed default addresses for demo1..demo6 and realistic tracking timelines for shipped/completed SW* orders."""
    ensure_shipping_tables()
    demo_addresses = [
        ("demo1", "工作室", "林深", "13800138101", "上海市", "上海市", "徐汇区", "淮海中路1288号声场工作室"),
        ("demo1", "家里", "林深", "13800138101", "上海市", "上海市", "静安区", "南京西路1601号1806室"),
        ("demo2", "工作室", "周岚", "13900139202", "北京市", "北京市", "朝阳区", "建国路88号现代城A座1402"),
        ("demo3", "公司", "陈默", "13700137303", "广东省", "深圳市", "南山区", "科技园南区数字音频大楼8F"),
        ("demo4", "琴房", "苏禾", "13600136404", "浙江省", "杭州市", "西湖区", "文三路259号星海音乐教室"),
        ("demo5", "排练房", "顾北", "13500135505", "四川省", "成都市", "锦江区", "东大街下东大街段216号排练房"),
        ("demo6", "家里", "许清", "13800138606", "广东省", "广州市", "天河区", "珠江新城冼村路11号2608"),
    ]
    now = datetime.now(UTC)
    with db() as conn:
        for owner, label, r_name, r_phone, prov, city, dist, detail in demo_addresses:
            exists_acc = conn.execute("SELECT 1 FROM account WHERE name=%s", (owner,)).fetchone()
            if not exists_acc:
                continue
            aid = uuid5(NAMESPACE_URL, f"ccshop-addr-{owner}-{label}")
            is_def = not (owner == "demo1" and label == "家里")
            conn.execute(
                """INSERT INTO shipping_address(
                       id, owner, label, receiver_name, receiver_phone,
                       province, city, district, detail, is_default
                   ) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (id) DO NOTHING""",
                (aid, owner, label, r_name, r_phone, prov, city, dist, detail, is_def),
            )

        # Seed realistic multi-node tracking timelines for shipped (950013..950015) and completed (950019..950028) orders
        seeded_timelines = [
            (950013, "顺丰速运（防震专递）", "SF1689204410231", [
                (72, "ORDER_PLACED", "上海市", "买家已下单，选择顺丰防震专递"),
                (67, "PACKED", "上海·木鸣工坊仓", "制琴师已完成 12 品 2.2mm 弦距与八度音准校准，置入 Boveda 49% 恒湿包封箱"),
                (60, "PICKED_UP", "上海青浦集散中心", "顺丰速运已揽收，防震标贴与保价已核验"),
                (36, "IN_TRANSIT", "上海浦西转运中心", "快件已发车，发往【上海徐汇营业点】"),
                (6, "OUT_FOR_DELIVERY", "上海徐汇淮海营业点", "派送员【王师傅 138****4412】正在派送，请注意开箱验琴"),
            ]),
            (950014, "德邦大件乐器专递", "DPK908823411209", [
                (74, "ORDER_PLACED", "北京市", "买家已下单，选择大件乐器木架专运"),
                (68, "PACKED", "杭州·脉冲实验室仓", "已完成 88 键全键触后测试与固件升级，定制防震珍珠棉与木架加固"),
                (58, "PICKED_UP", "杭州萧山大件分拨中心", "德邦大件乐器专递已上门揽收"),
                (22, "IN_TRANSIT", "北京大兴转运中心", "大件木架完好到达北京转运中心，正在安排朝阳区专车派送"),
            ]),
            (950015, "顺丰速运（防震专递）", "SF1689204419908", [
                (48, "ORDER_PLACED", "深圳市", "买家已下单，选择顺丰防震专递"),
                (42, "PACKED", "广州·声场工作室仓", "已完成立体声通电测试与原装 9V 电源核验，防静电袋封箱"),
                (38, "PICKED_UP", "广州白云集散中心", "顺丰速运已揽收"),
                (14, "IN_TRANSIT", "深圳南山集散中心", "快件已到达【深圳南山科技园营业点】，预计今日送达"),
            ]),
            (950019, "顺丰速运（防震专递）", "SF1689100234811", [
                (144, "ORDER_PLACED", "上海市", "买家已下单，选择顺丰防震专递"),
                (138, "PACKED", "上海·木鸣工坊仓", "完成电吉他出厂质检与防震封箱"),
                (120, "PICKED_UP", "上海集散中心", "顺丰速运已揽收并干线发出"),
                (96, "DELIVERED", "上海市徐汇区", "本人已签收（确认收货，开启 7 天试音保障）"),
            ]),
            (950020, "顺丰速运（防震专递）", "SF1689100234922", [
                (120, "ORDER_PLACED", "北京市", "买家已下单，选择顺丰防震专递"),
                (114, "PACKED", "杭州·脉冲实验室仓", "完成电源与振荡器漂移核验，原箱封装"),
                (96, "PICKED_UP", "杭州分拨中心", "顺丰速运已揽收发往北京"),
                (72, "DELIVERED", "北京市朝阳区", "已签收确认"),
            ]),
            (950021, "顺丰速运（防震专递）", "SF1689100235033", [
                (168, "ORDER_PLACED", "深圳市", "买家已下单，选择顺丰防震专递"),
                (160, "PACKED", "广州·声场工作室仓", "原厂塑封核验无误发出"),
                (132, "DELIVERED", "深圳市南山区", "已签收确认"),
            ]),
            (950022, "顺丰速运（防震专递）", "SF1689100235144", [
                (144, "ORDER_PLACED", "杭州市", "买家已下单，选择顺丰防震专递"),
                (136, "PACKED", "苏州·爱乐管弦仓", "琴码防护海绵与防潮袋加固封箱"),
                (108, "DELIVERED", "杭州市西湖区", "已签收确认"),
            ]),
            (950023, "德邦大件乐器专递", "DPK908811223344", [
                (192, "ORDER_PLACED", "成都市", "买家已下单，选择大件乐器木架专运"),
                (180, "PACKED", "上海·节拍鼓房仓", "双箱防震护角打包完成"),
                (144, "DELIVERED", "成都市锦江区", "大件已签收确认"),
            ]),
            (950024, "顺丰速运（防震专递）", "SF1689100235255", [
                (120, "ORDER_PLACED", "广州市", "买家已下单，选择顺丰防震专递"),
                (112, "PACKED", "深圳·弦音补给站", "原装防伪码套装核对发出"),
                (84, "DELIVERED", "广州市天河区", "已签收确认"),
            ]),
        ]
        for order_id, carrier, tracking_no, steps in seeded_timelines:
            has_ev = conn.execute(
                "SELECT 1 FROM shipment_event WHERE order_id=%s LIMIT 1", (order_id,)
            ).fetchone()
            if has_ev:
                continue
            for hours_ago, stage, loc, desc in steps:
                conn.execute(
                    """INSERT INTO shipment_event(order_id, carrier, tracking_no, stage, location, description, created)
                       VALUES(%s, %s, %s, %s, %s, %s, %s)""",
                    (order_id, carrier, tracking_no, stage, loc, desc, now - timedelta(hours=hours_ago)),
                )
