"""Real mall transactions: selected cart items, buy-now independence and quote snapshots."""

from uuid import uuid4
from test_shopping import guest


def test_selected_checkout_and_buy_now_preserve_other_cart_intents():
    with guest() as a, guest() as b:
        a.post(
            "/api/shopping/cart",
            json={"sku": "AC-SKU-02", "previous": 0, "quantity": 2},
        ).raise_for_status()
        bag = (
            a.post(
                "/api/shopping/cart",
                json={"sku": "AC-SKU-04", "previous": 0, "quantity": 1},
            )
            .raise_for_status()
            .json()
        )
        assert all(line["variant_label"] != line["sku"] for line in bag["lines"])
        intent = {
            "operation": str(uuid4()),
            "version": bag["version"],
            "skus": ["AC-SKU-02"],
        }
        receipt = (
            a.post("/api/shopping/checkout", json=intent).raise_for_status().json()
        )
        assert a.post("/api/shopping/checkout", json=intent).json() == receipt
        assert (
            a.post(
                "/api/shopping/checkout", json={**intent, "skus": ["AC-SKU-04"]}
            ).status_code
            == 409
        )
        assert (
            b.get("/api/shopping/operations/" + intent["operation"]).status_code == 404
        )
        assert (
            a.get("/api/shopping/operations/" + intent["operation"]).json() == receipt
        )
        left = a.get("/api/shopping/cart").json()
        assert [(l["sku"], l["quantity"]) for l in left["lines"]] == [("AC-SKU-04", 1)]
        order = a.get(
            "/api/shopping/orders", params={"keyword": receipt["order_sn"]}
        ).json()["items"][0]
        assert order["amount_cents"] == 10400 and order["items"][0]["quantity"] == 2
        assert order["items"][0]["variant_label"] == "森林绿"

        preview = (
            a.get("/api/shopping/preview", params={"sku": "AC-SKU-04", "quantity": 2})
            .raise_for_status()
            .json()
        )
        assert preview["total_cents"] == 10800
        direct = {
            "operation": str(uuid4()),
            "version": preview["version"],
            "sku": "AC-SKU-04",
            "quantity": 2,
        }
        assert (
            a.post("/api/shopping/buy-now", json={**direct, "quantity": 1}).status_code
            == 409
        )
        assert (
            a.post(
                "/api/shopping/buy-now", json={**direct, "price_cents": 1}
            ).status_code
            == 422
        )
        bought = a.post("/api/shopping/buy-now", json=direct).raise_for_status().json()
        assert a.post("/api/shopping/buy-now", json=direct).json() == bought
        still = a.get("/api/shopping/cart").json()
        assert [(l["sku"], l["quantity"]) for l in still["lines"]] == [("AC-SKU-04", 1)]
        assert still["version"] == left["version"]
        assert a.get("/api/shopping/orders").json()["total"] == 2
        assert a.post("/api/shopping/pickup/" + bought["order_ref"], json={}).is_success
        item = a.post(
            "/api/tools/get_order", json={"order_ref": bought["order_ref"]}
        ).json()["items"][0]
        assert item["variant_label"] == "炭黑"
        quote = a.post(
            "/api/tools/check_return_eligibility",
            json={"order_item_ref": item["order_item_ref"]},
        ).json()
        assert (
            quote["variant_label"] == "炭黑"
            and quote["amount_cents"] == 10800
            and quote["quantity"] == 2
        )
        assert (
            a.post(
                "/api/shopping/checkout",
                json={
                    "operation": str(uuid4()),
                    "version": still["version"],
                    "skus": ["AC-SKU-04", "AC-SKU-04"],
                },
            ).status_code
            == 422
        )
        assert (
            a.post(
                "/api/shopping/checkout",
                json={
                    "operation": str(uuid4()),
                    "version": still["version"],
                    "skus": ["AC-SKU-05"],
                },
            ).status_code
            == 409
        )
        assert b.get("/api/shopping/orders").json()["total"] == 0
