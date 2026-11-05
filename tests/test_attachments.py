"""Private evidence is tested through real authenticated HTTP and PostgreSQL."""

import io
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx
from conftest import invoke, signed
from PIL import Image


def png(color="red", size=(24, 24)):
    result = io.BytesIO()
    Image.new("RGB", size, color).save(result, format="PNG")
    return result.getvalue()


def create(case):
    _, _, item, a, _ = case
    return invoke(
        a,
        "create_service_request",
        category="REPAIR",
        description="请核对图片中的商品问题",
        order_item_ref=item,
    )["ticket_ref"]


def test_private_image_upload_replay_scope_and_operator_version(case):
    shop, _, _, a, b = case
    ticket = create(case)
    url = "/api/tickets/" + ticket + "/attachments"
    data = png()
    headers = {"content-type": "image/png", "x-file-name": quote("../商品问题.png")}
    before = a.get("/api/tickets/" + ticket).json()
    with ThreadPoolExecutor(2) as pool:
        uploads = list(
            pool.map(lambda _: a.post(url, content=data, headers=headers), range(2))
        )
    assert all(r.status_code == 200 for r in uploads), [r.text for r in uploads]
    result = uploads[0].json()
    assert (
        len(result["attachments"]) == 1 and result["version"] == before["version"] + 1
    )
    photo = result["attachments"][0]
    assert uploads[1].json()["attachments"][0]["id"] == photo["id"]
    assert photo["name"] == "商品问题.png"
    image = a.get(photo["url"])
    assert image.content == data and image.headers["content-type"] == "image/png"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert "../" not in image.headers["content-disposition"]
    assert b.get(photo["url"]).status_code == 404
    assert b.post(url, content=data, headers=headers).status_code == 404
    assert b.post(photo["url"] + "/remove", json={}).status_code == 404
    with signed("demo6", "reference" if shop == "mall" else "mall") as other:
        assert other.get(photo["url"]).status_code == 404
    with httpx.Client(base_url="http://localhost:8780", trust_env=False) as anonymous:
        assert anonymous.get(photo["url"]).status_code == 401
    with signed("operator", "mall") as op:
        assert op.get(photo["url"]).content == data
        assert op.post(url, content=data, headers=headers).status_code == 403
        from uuid import uuid4

        r = op.post(
            "/api/ops/ticket/" + ticket,
            json={
                "version": before["version"],
                "status": "RESOLVED",
                "response": "未看到新图片就结束处理",
                "message_id": str(uuid4()),
            },
        )
        assert r.status_code == 409
    assert (
        a.post(url, content=data, headers={**headers, "X-CSRF": "bad"}).status_code
        == 403
    )
    removed = a.post(photo["url"] + "/remove", json={}).json()
    assert removed["attachments"] == []
    assert a.get(photo["url"]).status_code == 404
    assert (
        a.post(photo["url"] + "/remove", json={}).json()["version"]
        == removed["version"]
    )


def test_invalid_oversized_and_count_limited_images(case):
    _, _, _, a, _ = case
    ticket = create(case)
    url = "/api/tickets/" + ticket + "/attachments"
    assert (
        a.post(
            url,
            content=b"<script>alert(1)</script>",
            headers={"content-type": "image/png"},
        ).status_code
        == 415
    )
    assert (
        a.post(url, content=png(), headers={"content-type": "image/jpeg"}).status_code
        == 415
    )
    assert (
        a.post(
            url,
            content=b"x" * (3 * 1024 * 1024 + 1),
            headers={"content-type": "image/png"},
        ).status_code
        == 413
    )
    assert (
        a.post(
            url, content=png(size=(5000, 4000)), headers={"content-type": "image/png"}
        ).status_code
        == 415
    )
    assert a.get("/api/tickets/" + ticket).json()["attachments"] == []
    for color in ["red", "blue", "green", "yellow", "black"]:
        r = a.post(url, content=png(color), headers={"content-type": "image/png"})
        assert r.status_code == 200, r.text
    assert (
        a.post(
            url, content=png("white"), headers={"content-type": "image/png"}
        ).status_code
        == 409
    )
    for photo in a.get("/api/tickets/" + ticket).json()["attachments"]:
        assert a.post(photo["url"] + "/remove", json={}).status_code == 200
