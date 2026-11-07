import os
import json
from decimal import Decimal
import httpx
from .config import required, ROOT
from .time_format import utc_text
from .contracts import BusinessError, Quote

TAXONOMY = json.loads((ROOT / "data/policies/taxonomy.json").read_text())

ORDER_STATES = ["待付款", "待发货", "已发货", "已完成", "已关闭", "无效"]
RETURN_STATES = ["待商家审核", "退货中", "处理完成", "商家已拒绝"]


class Shop:
    def __init__(self, scope):
        self.s = scope
        self.ref = scope.shop == "reference"
        if scope.shop not in ("mall", "reference"):
            raise BusinessError("UNSUPPORTED_CAPABILITY", "未配置此商店")
        self.url = (
            "http://127.0.0.1:18786"
            if self.ref
            else os.getenv(
                "AFTERCARE_MALL_BRIDGE", "http://127.0.0.1:18785/agent-bridge/v1"
            )
        )
        self.headers = (
            {
                "X-Reference-Key": required("REFERENCE_SECRET"),
                "X-Customer": scope.member,
            }
            if self.ref
            else {"X-Bridge-Key": required("BRIDGE_SECRET"), "X-Member": scope.member}
        )

    def call(self, path, *, params=None, payload=None):
        with httpx.Client(trust_env=False, timeout=8) as client:
            r = client.request(
                "GET" if payload is None else "POST",
                self.url + path,
                headers=self.headers,
                params=params,
                json=payload,
            )
        if r.status_code == 404:
            raise BusinessError("NOT_FOUND", "未找到属于当前账号的记录")
        if r.status_code in (400, 422):
            raise BusinessError(
                "INVALID_ARGUMENT",
                "引用或查询条件格式有误",
                "按订单号搜索，使用返回的 order_ref 和 order_item_ref",
            )
        if r.status_code in (401, 403):
            raise BusinessError("FORBIDDEN", "商城拒绝本次访问")
        r.raise_for_status()
        data = r.json(parse_float=Decimal)
        if isinstance(data, dict) and data.get("error"):
            raise BusinessError(data["error"], "商店拒绝了本次操作")
        return data

    @staticmethod
    def key(value):
        if (
            not value
            or len(value) > 64
            or not all(c.isascii() and (c.isalnum() or c == "-") for c in value)
        ):
            raise BusinessError("INVALID_REF", "无效引用")
        return value

    def summary(self, r):
        if self.ref:
            return dict(
                order_ref=r["receipt"],
                order_sn=r["receipt"],
                raw_status=r["phase"],
                status={"received": "已完成", "pending": "处理中"}.get(
                    r["phase"], "需核查"
                ),
                create_time=utc_text(r["placed"]),
            )
        return dict(
            {**r, "create_time": utc_text(r.get("create_time"))},
            order_ref=str(r["order_ref"]),
            status=dict(enumerate(ORDER_STATES)).get(r["raw_status"], "需核查"),
        )

    def search(self, keyword="", page=1, since=None, until=None):
        params = {
            "q" if self.ref else "keyword": keyword,
            "p" if self.ref else "page": page,
        }
        params.update({k: v for k, v in {"since": since, "until": until}.items() if v})
        return [
            self.summary(r)
            for r in self.call("/purchases" if self.ref else "/orders", params=params)
        ]

    def order(self, ref):
        if not self.ref and not ref.isdecimal():
            exact = [r for r in self.search(keyword=ref) if r["order_sn"] == ref]
            if len(exact) != 1:
                raise BusinessError("NOT_FOUND", "未找到属于当前会员的订单号")
            ref = exact[0]["order_ref"]
        r = self.call(("/purchases/" if self.ref else "/orders/") + self.key(ref))
        out = self.summary(r)
        out["items"] = (
            [
                dict(
                    order_item_ref=l["code"],
                    title=l["article"],
                    sku=l["variant"],
                    quantity=l["units"],
                )
                for l in r["lines"]
            ]
            if self.ref
            else [dict(l, order_item_ref=str(l["order_item_ref"])) for l in r["items"]]
        )
        return out

    def quote(self, item):
        item = self.key(item)
        if self.ref:
            r = self.call(f"/lines/{item}/assessment")
            return Quote(
                order_ref=r["receipt"],
                order_item_ref=item,
                title=r["article"],
                sku=r["variant"],
                quantity=r["units"],
                amount_cents=r["unit_cost"] * r["units"],
                rule_version=r["tariff"],
                eligible=r["decision"] == "ELIGIBLE",
                decision=r["decision"],
                category_ref=r.get("assortment"),
                policy_category=TAXONOMY["reference"].get(r.get("assortment")),
                policy_date=r.get("calendar_date"),
                return_window_days=r.get("days_allowed"),
            )
        r = self.call("/returns/eligibility", payload={"order_item_ref": item})
        category = r.get("category_ref")
        r["category_ref"] = str(category) if category is not None else None
        r["policy_category"] = TAXONOMY["mall"].get(str(category))
        return Quote.model_validate(r)

    def submit(self, action):
        q = action["proposal"]
        op = str(action["id"])
        deadline = action["expires"].isoformat()
        if self.ref:
            data = self.call(
                "/claims",
                payload=dict(
                    code=q["order_item_ref"],
                    request=op,
                    until=deadline,
                    why=q["reason_code"] + " " + q["reason"],
                    accepted=[
                        q[k]
                        for k in (
                            "quantity",
                            "amount_cents",
                            "rule_version",
                            "title",
                            "sku",
                        )
                    ]
                    + (
                        [q.get("category_ref"), q["policy_date"]]
                        if "policy_date" in q
                        else []
                    ),
                ),
            )
            return str(data["ticket"])
        fields = {
            k: q.get(k)
            for k in (
                "order_item_ref",
                "reason_code",
                "reason",
                "quantity",
                "amount_cents",
                "rule_version",
                "title",
                "sku",
                "category_ref",
                "policy_date",
            )
        }
        return str(
            self.call(
                "/returns", payload=dict(**fields, operation_id=op, deadline=deadline)
            )["application_ref"]
        )

    def operation(self, op):
        r = self.call(
            ("/requests/" if self.ref else "/operations/") + self.key(str(op))
        )
        return str(r["ticket" if self.ref else "application_ref"])

    def normalized_claim(self, r):
        if self.ref:
            return dict(
                application_ref=str(r["ticket"]),
                order_ref=r["receipt"],
                order_item_ref=r["code"],
                title=r["article"],
                amount_cents=r["total"],
                raw_status=r["stage"],
                status={
                    "queued": "待商家审核",
                    "transporting": "退货中",
                    "settled": "处理完成",
                    "denied": "商家已拒绝",
                }.get(r["stage"], "需核查"),
                sku=r.get("variant"),
                quantity=r.get("units"),
                created_at=None,
            )
        return dict(
            r,
            application_ref=str(r["application_ref"]),
            order_ref=str(r["order_ref"]),
            order_item_ref=str(r["order_item_ref"])
            if r.get("order_item_ref") is not None
            else None,
            created_at=utc_text(r.get("created_at")),
            amount_cents=int(r["amount_cents"])
            if r.get("amount_cents") is not None
            else None,
            status=dict(enumerate(RETURN_STATES)).get(r.get("raw_status"), "需核查"),
        )

    def applications(self, order=None):
        return [
            self.normalized_claim(r)
            for r in self.call(
                "/claims" if self.ref else "/returns",
                params={("receipt" if self.ref else "order_ref"): self.key(order)}
                if order
                else {},
            )
        ]

    def application_page(
        self, keyword="", status="all", before=None, limit=20, order=None
    ):
        if self.ref:
            params = {"phrase": keyword, "stage_group": status, "take": limit}
            if before:
                params["before_ticket"] = before
            if order:
                params["receipt"] = self.key(order)
            raw = self.call("/claim-window", params=params)
            return {
                "items": [self.normalized_claim(r) for r in raw["records"]],
                "counts": raw["tallies"],
                "total": raw["total"],
                "next_before": raw["older_than"],
            }
        params = {"keyword": keyword, "state": status, "size": limit}
        if before:
            params["before"] = before
        if order:
            params["order_ref"] = self.key(order)
        raw = self.call("/returns/page", params=params)
        return {**raw, "items": [self.normalized_claim(r) for r in raw["items"]]}

    def application(self, ref):
        return self.normalized_claim(
            self.call(("/claims/" if self.ref else "/returns/") + self.key(ref))
        )
